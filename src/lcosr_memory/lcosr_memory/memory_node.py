#!/usr/bin/env python3
# LCOS-R Memory Node (EW-CMF Frontend)
# Subscribes to ObjectEvidence and stores it in SQLite.
# Provides query service and periodic summary publication.

import sqlite3
import os
import json
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from builtin_interfaces.msg import Time as TimeMsg

from lcosr_interfaces.msg import ObjectEvidence, BlackboxEvent
from std_msgs.msg import String as StringSummary


class MemoryNode(Node):
    def __init__(self):
        super().__init__('memory_node')

        # Parameters
        default_db_dir = os.path.expanduser('~/.lcosr')
        default_db_path = os.path.join(default_db_dir, 'memory.db')
        self.declare_parameter('db_path', default_db_path)
        self.declare_parameter('sqlite_busy_timeout_ms', 5000)
        self.declare_parameter('sqlite_journal_mode', 'WAL')
        self.declare_parameter('evidence_topic', '/lcosr/perception/object_evidence')

        self.db_path = os.path.expanduser(str(self.get_parameter('db_path').value))
        self.sqlite_busy_timeout_ms = int(
            self.get_parameter('sqlite_busy_timeout_ms').value
        )
        self.sqlite_journal_mode = str(
            self.get_parameter('sqlite_journal_mode').value
        ).strip().upper()
        evidence_topic = self.get_parameter('evidence_topic').value

        # Database setup
        db_dir = os.path.dirname(self.db_path) or default_db_dir
        os.makedirs(db_dir, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._configure_sqlite()
        self._init_db()

        self.get_logger().info(
            f'Memory database initialized at {self.db_path} '
            f'(journal_mode={self.sqlite_journal_mode}, '
            f'busy_timeout={self.sqlite_busy_timeout_ms}ms)'
        )

        # Subscribers
        qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
            depth=10
        )
        self.sub_evidence = self.create_subscription(
            ObjectEvidence,
            evidence_topic,
            self._on_evidence,
            qos
        )
        self.get_logger().info(f'[MEM] Subscribed to evidence topic: {evidence_topic}')

        # Publishers
        self.pub_blackbox = self.create_publisher(BlackboxEvent, '/lcosr/blackbox/event', 10)
        self.pub_summary = self.create_publisher(StringSummary, '/lcosr/memory/summary', 10)

        # Timers
        self.create_timer(5.0, self._publish_summary)

        # Counters
        self.evidence_counter = 0
        self.start_time = self.get_clock().now()

    def _configure_sqlite(self):
        cursor = self.conn.cursor()
        cursor.execute(f'PRAGMA journal_mode={self.sqlite_journal_mode}')
        row = cursor.fetchone()
        if row and str(row[0]).upper() != self.sqlite_journal_mode:
            self.get_logger().warning(
                f'[MEM] Requested journal_mode={self.sqlite_journal_mode}, '
                f'actual={row[0]}'
            )
        cursor.execute('PRAGMA synchronous=NORMAL')
        cursor.execute(f'PRAGMA busy_timeout={self.sqlite_busy_timeout_ms}')
        self.conn.commit()

    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS objects (
                id TEXT PRIMARY KEY,
                object_type TEXT NOT NULL,
                source_robot TEXT,
                source_sensor TEXT DEFAULT '',
                confidence REAL DEFAULT 0.0,
                verified INTEGER DEFAULT 0,
                pos_x REAL DEFAULT 0.0,
                pos_y REAL DEFAULT 0.0,
                pos_z REAL DEFAULT 0.0,
                ori_x REAL DEFAULT 0.0,
                ori_y REAL DEFAULT 0.0,
                ori_z REAL DEFAULT 0.0,
                ori_w REAL DEFAULT 1.0,
                frame_id TEXT DEFAULT '',
                affordances TEXT DEFAULT '[]',
                risk_level TEXT DEFAULT 'low',
                description TEXT DEFAULT '',
                status TEXT DEFAULT 'observed',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        ''')
        self._ensure_object_columns(cursor)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mission_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT,
                source TEXT,
                description TEXT,
                severity TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        ''')
        self.conn.commit()

    def _ensure_object_columns(self, cursor):
        cursor.execute('PRAGMA table_info(objects)')
        existing = {row[1] for row in cursor.fetchall()}
        columns = {
            'source_sensor': "TEXT DEFAULT ''",
            'verified': 'INTEGER DEFAULT 0',
            'frame_id': "TEXT DEFAULT ''",
            'affordances': "TEXT DEFAULT '[]'",
            'risk_level': "TEXT DEFAULT 'low'",
        }
        for column, definition in columns.items():
            if column not in existing:
                cursor.execute(f'ALTER TABLE objects ADD COLUMN {column} {definition}')

    def _on_evidence(self, msg: ObjectEvidence):
        self.evidence_counter += 1
        pose = msg.pose.pose
        frame_id = msg.pose.header.frame_id
        affordances_json = json.dumps(list(msg.affordances), ensure_ascii=False)
        status = 'verified' if msg.verified else 'observed'
        description = (
            f'sensor={msg.source_sensor}; risk={msg.risk_level}; '
            f'affordances={list(msg.affordances)}'
        )
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO objects (id, object_type, source_robot, confidence,
                                 source_sensor, verified,
                                 pos_x, pos_y, pos_z,
                                 ori_x, ori_y, ori_z, ori_w,
                                 frame_id, affordances, risk_level,
                                 description, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                object_type = excluded.object_type,
                source_robot = excluded.source_robot,
                source_sensor = excluded.source_sensor,
                confidence = excluded.confidence,
                verified = excluded.verified,
                pos_x = excluded.pos_x,
                pos_y = excluded.pos_y,
                pos_z = excluded.pos_z,
                ori_x = excluded.ori_x,
                ori_y = excluded.ori_y,
                ori_z = excluded.ori_z,
                ori_w = excluded.ori_w,
                frame_id = excluded.frame_id,
                affordances = excluded.affordances,
                risk_level = excluded.risk_level,
                description = excluded.description,
                status = excluded.status,
                updated_at = datetime('now')
        ''', (
            msg.object_id, msg.object_type, msg.source_robot, msg.confidence,
            msg.source_sensor, int(msg.verified),
            pose.position.x, pose.position.y, pose.position.z,
            pose.orientation.x, pose.orientation.y, pose.orientation.z, pose.orientation.w,
            frame_id, affordances_json, msg.risk_level,
            description, status
        ))
        self.conn.commit()

        self.get_logger().info(
            f'[MEM] Stored {msg.object_type}:{msg.object_id} '
            f'(conf={msg.confidence:.2f}, src={msg.source_robot}/{msg.source_sensor}, '
            f'affordances={list(msg.affordances)})'
        )

        # Publish blackbox event
        bbox = BlackboxEvent()
        bbox.event_type = 'system_event'
        bbox.source = 'memory_node'
        bbox.severity = 'info'
        bbox.description = (
            f'Object evidence stored: {msg.object_type}:{msg.object_id} '
            f'conf={msg.confidence:.2f}'
        )
        now = self.get_clock().now()
        bbox.mission_time_sec = (now - self.start_time).nanoseconds * 1e-9
        bbox.stamp = now.to_msg()
        self.pub_blackbox.publish(bbox)

    def _publish_summary(self):
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*), object_type FROM objects GROUP BY object_type')
        rows = cursor.fetchall()
        summary = {}
        for count, otype in rows:
            summary[otype] = count
        self.get_logger().info(f'[MEM] Memory summary: {json.dumps(summary)}')

    def get_object_by_id(self, object_id: str):
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM objects WHERE id = ?', (object_id,))
        row = cursor.fetchone()
        return row

    def get_all_objects(self):
        cursor = self.conn.cursor()
        cursor.execute('SELECT id, object_type, source_robot, confidence, status FROM objects')
        return cursor.fetchall()

    def destroy_node(self):
        self.conn.close()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = MemoryNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
