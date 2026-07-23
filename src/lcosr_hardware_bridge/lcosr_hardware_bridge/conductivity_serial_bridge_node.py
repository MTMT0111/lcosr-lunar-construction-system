#!/usr/bin/env python3

import json
import queue
import sys
import threading
import time
from typing import Optional

from lcosr_interfaces.msg import BlackboxEvent
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class ConductivitySerialBridgeNode(Node):
    def __init__(self):
        super().__init__('conductivity_serial_bridge_node')

        self.declare_parameter('port', '/dev/ttyUSB0')
        self.declare_parameter('baudrate', 115200)
        self.declare_parameter('connector_id_default', 'connector_base')
        self.declare_parameter('publish_topic', '/lcosr/conductivity/status')
        self.declare_parameter('read_timeout_sec', 1.0)
        self.declare_parameter('stale_timeout_sec', 5.0)
        self.declare_parameter('allow_mock_stdin', False)

        self.port = str(self.get_parameter('port').value)
        self.baudrate = int(self.get_parameter('baudrate').value)
        self.connector_id_default = str(
            self.get_parameter('connector_id_default').value
        )
        publish_topic = str(self.get_parameter('publish_topic').value)
        self.read_timeout_sec = float(self.get_parameter('read_timeout_sec').value)
        self.stale_timeout_sec = float(self.get_parameter('stale_timeout_sec').value)
        self.allow_mock_stdin = self._as_bool(
            self.get_parameter('allow_mock_stdin').value
        )

        self.publisher = self.create_publisher(String, publish_topic, 10)
        self.blackbox_publisher = self.create_publisher(
            BlackboxEvent, '/lcosr/blackbox/event', 10
        )

        self.start_time = self.get_clock().now()
        self.last_valid_receive_time = None
        self.stale_reported = False
        self.stop_event = threading.Event()
        self.line_queue: queue.Queue = queue.Queue()

        if self.allow_mock_stdin:
            self.reader_thread = threading.Thread(
                target=self._stdin_reader_loop,
                name='conductivity_mock_stdin_reader',
                daemon=True,
            )
        else:
            self.reader_thread = threading.Thread(
                target=self._serial_reader_loop,
                name='conductivity_serial_reader',
                daemon=True,
            )
        self.reader_thread.start()

        self.create_timer(0.1, self._drain_queue)
        self.create_timer(0.5, self._check_stale)

        source_desc = 'stdin mock mode' if self.allow_mock_stdin else self.port
        self.get_logger().info(
            '[HWBRIDGE] Conductivity serial bridge started '
            f'(source={source_desc}, baudrate={self.baudrate})'
        )

    def _as_bool(self, value) -> bool:
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ('1', 'true', 'yes', 'on')

    def _stdin_reader_loop(self):
        self.get_logger().info('[HWBRIDGE] Mock stdin input enabled')
        while not self.stop_event.is_set():
            line = sys.stdin.readline()
            if line == '':
                time.sleep(0.1)
                continue
            self.line_queue.put(('line', line.strip()))

    def _serial_reader_loop(self):
        serial_mod = None
        while not self.stop_event.is_set():
            if serial_mod is None:
                try:
                    import serial as serial_mod_import
                    serial_mod = serial_mod_import
                except ImportError as exc:
                    self.line_queue.put((
                        'event',
                        'conductivity_serial_error',
                        f'pyserial not available: {exc}',
                        'warn',
                    ))
                    time.sleep(2.0)
                    continue

            try:
                with serial_mod.Serial(
                    self.port,
                    self.baudrate,
                    timeout=self.read_timeout_sec,
                ) as serial_conn:
                    self.line_queue.put((
                        'event',
                        'conductivity_serial_opened',
                        f'serial bridge connected to {self.port} @ {self.baudrate}',
                        'info',
                    ))
                    while not self.stop_event.is_set():
                        raw_line = serial_conn.readline()
                        if not raw_line:
                            continue
                        line = raw_line.decode('utf-8', errors='replace').strip()
                        if line:
                            self.line_queue.put(('line', line))
            except Exception as exc:
                self.line_queue.put((
                    'event',
                    'conductivity_serial_error',
                    f'serial read error on {self.port}: {exc}',
                    'warn',
                ))
                time.sleep(1.0)

    def _drain_queue(self):
        while True:
            try:
                item = self.line_queue.get_nowait()
            except queue.Empty:
                break

            if not item:
                continue

            item_type = item[0]
            if item_type == 'line':
                self._handle_line(item[1])
            elif item_type == 'event':
                _, event_type, description, severity = item
                self.get_logger().info(f'[HWBRIDGE] {description}')
                self._publish_blackbox_event(event_type, description, severity)

    def _handle_line(self, line: str):
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            description = f'Invalid conductivity JSON: {exc.msg}'
            self.get_logger().warning(f'[HWBRIDGE] {description}: {line}')
            self._publish_blackbox_event(
                'conductivity_parse_error',
                f'{description}: {line}',
                'warn',
            )
            return

        normalized = self._normalize_payload(payload)
        if normalized is None:
            return

        msg = String()
        msg.data = json.dumps(normalized)
        self.publisher.publish(msg)
        self.last_valid_receive_time = time.monotonic()
        self.stale_reported = False

        description = (
            f'{normalized["connector_id"]} continuity={normalized["continuity"]} '
            f'resistance={normalized["resistance_ohm"]:.2f}'
        )
        self.get_logger().info(f'[HWBRIDGE] Published {description}')
        self._publish_blackbox_event(
            'conductivity_serial_received',
            description,
            'info',
        )

    def _normalize_payload(self, payload: object) -> Optional[dict]:
        if not isinstance(payload, dict):
            self._publish_blackbox_event(
                'conductivity_parse_error',
                'conductivity payload must be a JSON object',
                'warn',
            )
            return None

        normalized = dict(payload)
        connector_id = str(normalized.get('connector_id', '')).strip()
        if not connector_id:
            connector_id = self.connector_id_default

        try:
            continuity = self._as_bool_required(normalized['continuity'])
            resistance_ohm = float(normalized['resistance_ohm'])
            contact_force_n = float(normalized['contact_force_n'])
        except KeyError as exc:
            field_name = str(exc).strip("'")
            self._publish_blackbox_event(
                'conductivity_parse_error',
                f'missing required field: {field_name}',
                'warn',
            )
            return None
        except (TypeError, ValueError) as exc:
            self._publish_blackbox_event(
                'conductivity_parse_error',
                f'invalid field type: {exc}',
                'warn',
            )
            return None

        normalized['connector_id'] = connector_id
        normalized['continuity'] = continuity
        normalized['resistance_ohm'] = resistance_ohm
        normalized['contact_force_n'] = contact_force_n
        normalized['source'] = str(
            normalized.get('source', 'serial_conductivity')
        )
        return normalized

    def _as_bool_required(self, value) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in ('1', 'true', 'yes', 'on'):
                return True
            if lowered in ('0', 'false', 'no', 'off'):
                return False
        raise ValueError(f'continuity must be bool-like, got {value!r}')

    def _check_stale(self):
        if self.last_valid_receive_time is None:
            return
        if self.stale_reported:
            return
        if (time.monotonic() - self.last_valid_receive_time) < self.stale_timeout_sec:
            return

        self.stale_reported = True
        description = (
            f'conductivity input stale for more than {self.stale_timeout_sec:.1f}s'
        )
        self.get_logger().warning(f'[HWBRIDGE] {description}')
        self._publish_blackbox_event(
            'conductivity_stale',
            description,
            'warn',
        )

    def _publish_blackbox_event(self, event_type: str, description: str, severity: str):
        event = BlackboxEvent()
        event.event_type = event_type
        event.source = 'conductivity_serial_bridge_node'
        event.severity = severity
        event.description = description
        now = self.get_clock().now()
        event.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        event.stamp = now.to_msg()
        self.blackbox_publisher.publish(event)

    def destroy_node(self):
        self.stop_event.set()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = ConductivitySerialBridgeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
