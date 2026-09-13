"""Golden protocol vectors, source timing boundaries and recorded-data checks."""
import json
from pathlib import Path
import unittest

from micron_reference import (Component, FIELDS, KEYS, Packet, Processor,
                              commands, decode, make_suite, keypad_references)

ROOT = Path(__file__).resolve().parents[1]


def feed(p, packet, start=40000, period=500):
    bits = ''.join(f'{v:08b}' for v in packet.normalized_bytes())
    return [p.edge(start+i*period, int(bit)) for i, bit in enumerate(bits)]


class ReferenceTests(unittest.TestCase):
    def test_all_keypad_outputs(self):
        cases = keypad_references(0x381F, 'inverted')['cases']
        self.assertEqual(len(cases), 13)
        self.assertEqual({c['key'] for c in cases}, {'idle', *KEYS})
        self.assertEqual(len({c['reference']['wire_hex'] for c in cases}), 13)
        for case in cases:
            command = int(case['command'], 16)
            expected = f'{command:07b}' + '0'*17
            self.assertEqual(case['virtual_drive_frames'], [expected, expected, '0'*24])
            self.assertEqual(case['repeats_remaining'], 0)
            for name in ('reference', 'ignored_bit_1_alternative'):
                p = decode(bytes.fromhex(case[name]['wire_hex']))
                self.assertEqual((p.command, p.status), (command, 0x381F))

    def test_known_key_vectors(self):
        for key, wire, command in [('1', '6F C7 E0', 0x48),
                                   ('2', 'AF C7 E0', 0x28),
                                   ('3', 'CF C7 E0', 0x18)]:
            p = decode(bytes.fromhex(wire))
            self.assertEqual((p.command, p.status), (command, 0x381F))
            self.assertEqual(p.describe()['key'], key)
            self.assertEqual(p.describe()['wire_hex'], wire)

    def test_all_source_key_constants(self):
        self.assertEqual(commands('123456789*0#'),
                         [0x48, 0x28, 0x18, 0x44, 0x24, 0x14,
                          0x42, 0x22, 0x12, 0x41, 0x21, 0x11])
        with self.assertRaises(ValueError):
            commands('1x')

    def test_ignored_bit_and_status_order(self):
        a = decode(bytes.fromhex('91 12 34'), 'direct')
        self.assertEqual((a.command, a.status, a.ignored_bit), (0x48, 0x1234, 1))
        self.assertEqual(a.normalized_bytes(), bytes.fromhex('91 12 34'))

    def test_exhaustive_status_roundtrip(self):
        for status in range(65536):
            p = Packet(0x48, status, status & 1)
            for polarity in ('direct', 'inverted'):
                normal = p.normalized_bytes()
                wire = bytes(v ^ (255 if polarity == 'inverted' else 0) for v in normal)
                self.assertEqual(decode(wire, polarity), p)

    def test_sweep_has_independent_changes(self):
        suite = make_suite(0x381F, 'inverted')
        self.assertEqual(len(suite['cases']), 28)
        for bit, case in enumerate(suite['cases'][:16]):
            self.assertEqual(int(case['reference']['status'], 16) ^ 0x381F, 1 << bit)
            self.assertEqual(case['reference']['command'], '0x00')
        self.assertEqual(suite['cases'][0]['reference']['wire_hex'], 'FF C7 E1')

    def test_source_gap_is_strictly_greater_than_30_ms(self):
        for gap, expected in [(30000, 1), (31000, 2)]:
            p = Processor()
            feed(p, Packet(0, 0x1234))
            feed(p, Packet(0, 0x5678), start=51500+gap)
            self.assertEqual(p.packets_received, expected)

    def test_observed_32ms_frames_need_explicit_adaptation(self):
        for gap, expected in [(30, 1), (5, 3)]:
            p = Processor(frame_gap_ms=gap)
            for start in [40000, 72000, 104000]:
                feed(p, Packet(0, 0x381F), start=start)
            self.assertEqual(p.packets_received, expected)

    def test_filter_boundary_and_interference_counters(self):
        p = Processor()
        p.edge(40000, 0)
        self.assertFalse(p.edge(40099, 1)['accepted'])
        self.assertTrue(p.edge(40100, 1)['accepted'])
        for i in range(22):
            p.edge(40600+i*500, 0)
        self.assertEqual((p.interrupts, p.bits_received, p.packets_received,
                          p.packets_with_interference), (25, 24, 1, 1))

    def test_partial_frame_restarts_without_stale_bits(self):
        p = Processor()
        for i in range(11):
            p.edge(40000+i*500, 1)
        results = feed(p, Packet(0x28, 0x1234), start=100000)
        self.assertEqual(results[-1]['packet'], Packet(0x28, 0x1234))
        self.assertEqual(p.packets_received, 1)

    def test_virtual_write_seven_bits_release_and_two_repeats(self):
        p = Processor()
        p.queue_write(KEYS['1'], repeat=2)
        for start in (40000, 100000):
            result = feed(p, Packet(0, 0), start=start)
            self.assertEqual([r['drive'] for r in result[:8]], [1, 0, 0, 1, 0, 0, 0, 0])
            self.assertTrue(all(r['drive'] == 0 for r in result[8:]))
        self.assertEqual(p.command_repeat, 0)
        self.assertTrue(all(r['drive'] == 0 for r in feed(p, Packet(0, 0), start=160000)))

    def test_microsecond_wrap(self):
        p = Processor()
        p.last_interrupt_us = 0xFFFFFFCE  # 50 us before wrap
        self.assertFalse(p.edge(2**32+49, 0)['accepted'])
        self.assertTrue(p.edge(2**32+50, 0)['accepted'])

    def test_loop_timeout_dedupe_and_queue(self):
        c = Component()
        c.press('12')
        self.assertNotIn('queued_write', c.loop(239))
        self.assertEqual(c.loop(240)['queued_write'], '0x48')
        self.assertNotIn('queued_write', c.loop(479))
        self.assertEqual(c.loop(480)['queued_write'], '0x28')
        feed(c.processor, Packet(0x28, FIELDS['zone1']), start=500000)
        self.assertTrue(c.loop(560)['connected'])  # last packet ms = 511
        self.assertFalse(c.loop(561)['connected'])
        self.assertEqual(c.processor.packet.status, 0)
        self.assertNotIn('status_text', c.loop(562))

    def test_saved_controlled_zone_changes(self):
        for suffix, mask in [('04', 2), ('05-repeat', 4), ('06', 8), ('07', 16)]:
            j = json.loads((ROOT/'captures/keypad'/f'2026-09-13-indicators-{suffix}.json').read_text())
            for f in j['analysis']['frames']:
                p = decode(bytes.fromhex(f['hex_msb_first']))
                self.assertEqual(p.status & 0x1F, 0x1F ^ mask)


if __name__ == '__main__':
    unittest.main()
