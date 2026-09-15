"""Offline checks for drive inversion, reply parsing and experiment guardrails."""
import argparse
import unittest
from keypad_tx import (parse_frame, transaction, readback, batch_transaction,
                       batch_readback, zone_walk_frames, run_zone_walk,
                       refresh_plan, compact_batch, Terminal)


class TransmitTests(unittest.TestCase):
    def test_decimal_firmware_readback(self):
        self.assertTrue(readback('TX: 0(255) 56(199) 66(189)', parse_frame('FF C7 BD'))['status_matches'])
    def test_buffered_refresh_covers_dwell_and_fifo(self):
        plan = refresh_plan([2, 5, 7], 2, 1)
        for stage, zone in enumerate([2, 5, 7] * 2):
            selected = [b for b in plan if b['stage'] == stage]
            self.assertEqual(sum(len(b['frames']) for b in selected), 31)
            self.assertTrue(all(b['zone'] == zone for b in selected))
        self.assertTrue(all(len((b['command'] + '\r').encode()) * 2 < 128 for b in plan))
        self.assertEqual(sum(len(b['frames']) for b in plan if b['stage'] is None), 8)
        self.assertTrue(all(b['command'].endswith('D:19') for b in plan))

    def test_two_command_pipeline_and_split_responses(self):
        class FakePort:
            def __init__(self):
                self.replies = bytearray()
                self.writes = []
            def write(self, payload):
                self.writes.append(payload)
                import re
                reply = ''
                for values in re.findall(r'\{([^}]+)\}', payload.decode()):
                    tx = [int(v) for v in values.split()]
                    reply += 'TX: ' + ' '.join(f'0x{x:02X}(0x{x^255:02X})' for x in tx) + '\r\n'
                self.replies.extend((reply + 'SPI> \x03').encode())
            def flush(self):
                pass
            def read(self, count):
                part = bytes(self.replies[:7])
                del self.replies[:7]
                return part
        port = FakePort()
        plan = refresh_plan([2], 1, .5)
        terminal = Terminal(port, [])
        replies = list(terminal.stream_batches(plan))
        self.assertEqual(len(replies), len(plan))
        self.assertEqual(len(port.writes), len(plan))
        self.assertTrue(all(r['status_matches'] for _, result, _ in replies for r in result))

    def test_zone_walk_vectors(self):
        self.assertEqual([f.hex(' ').upper() for f in zone_walk_frames()],
                         ['FF C7 BE', 'FF C7 BD', 'FF C7 BB', 'FF C7 B7',
                          'FF C7 AF', 'FF C7 9F', 'FF C6 BF', 'FF C5 BF'])

    def test_zone_walk_dwell_and_restore(self):
        clock = [0.0]
        calls = []
        class FakeTerminal:
            def exchange(self, command, timeout):
                calls.append(command)
                clock[0] += .3
                frames = command.split(' D:19 ')
                lines = []
                for frame in frames:
                    tx = [int(x, 16) for x in frame.strip('{} ').split()]
                    lines.append('TX: ' + ' '.join(f'0x{x:02X}(0x{x ^ 255:02X})' for x in tx))
                return '\n'.join(lines)
        result = {'events': []}
        run_zone_walk(FakeTerminal(), result, 1, now=lambda: clock[0],
                      sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds))
        self.assertEqual([e['host_start_s'] for e in result['events']], list(range(8)))
        self.assertTrue(all(e['host_duration_s'] == 1 for e in result['events']))
        self.assertEqual(len(calls), 9)
        self.assertEqual(calls[-1], batch_transaction([parse_frame('FF C7 BF')] * 8, 19))

    def test_device_batch(self):
        frames = [parse_frame('FF C7 BF'), parse_frame('FF E7 BF')]
        self.assertEqual(batch_transaction(frames, 19), '{ 0x00 0x38 0x40 } D:19 { 0x00 0x18 0x40 }')
        replies = batch_readback('TX: 0x00(0xFF) 0x38(0xC7) 0x40(0xBF)\nTX: 0x00(0xFF) 0x18(0xE7) 0x40(0xBF)', frames)
        self.assertTrue(all(r['status_matches'] for r in replies))
        with self.assertRaises(RuntimeError):
            batch_readback('TX: 0x00(0xFF) 0x38(0xC7) 0x40(0xBF)', frames)
        with self.assertRaises(ValueError):
            batch_transaction(frames * 5, 19)

    def test_scoped_golden(self):
        frame = parse_frame('FF C7 BF')
        self.assertEqual(transaction(frame), '{ 0x00 0x38 0x40 }')
        result = readback('TX: 0x00(0xFF) 0x38(0xC7) 0x40(0xBF)', frame)
        self.assertTrue(result['status_matches'])

    def test_key_response_is_not_status_error(self):
        result = readback('TX: 0x00(0x6F) 0x38(0xC7) 0x40(0xBF)', parse_frame('FF C7 BF'))
        self.assertTrue(result['status_matches'])
        self.assertEqual(result['key_command'], 0x48)

    def test_mismatch_and_truncated_reply(self):
        frame = parse_frame('FF C7 BF')
        self.assertFalse(readback('TX: 0x00(0xFF) 0x38(0xC6) 0x40(0xBF)', frame)['status_matches'])
        with self.assertRaises(RuntimeError):
            readback('TX: 0x00(0xFF)', frame)
        with self.assertRaises(RuntimeError):
            readback('TX: 0xFF(0xFF) 0x38(0xC7) 0x40(0xBF)', frame)

    def test_cannot_assert_key_slots(self):
        for value in ['6F C7 BF', 'FF C7', 'garbage']:
            with self.assertRaises(argparse.ArgumentTypeError):
                parse_frame(value)


if __name__ == '__main__':
    unittest.main()
