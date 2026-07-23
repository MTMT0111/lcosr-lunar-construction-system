#!/usr/bin/env python3

from typing import Dict, List

import rclpy
from rclpy.node import Node
import yaml

from ament_index_python.packages import get_package_share_directory
from lcosr_interfaces.msg import ObjectEvidence


class AffordanceNode(Node):
    def __init__(self):
        super().__init__('affordance_node')

        default_mapping = (
            get_package_share_directory('lcosr_affordance')
            + '/config/affordance_mapping.yaml'
        )
        self.declare_parameter('input_topic', '/lcosr/perception/object_evidence')
        self.declare_parameter('output_topic', '/lcosr/affordance/object_evidence')
        self.declare_parameter('affordance_mapping_file', default_mapping)

        input_topic = self.get_parameter('input_topic').value
        output_topic = self.get_parameter('output_topic').value
        mapping_file = self.get_parameter('affordance_mapping_file').value
        self.mapping = self._load_mapping(mapping_file)

        self.pub_evidence = self.create_publisher(ObjectEvidence, output_topic, 10)
        self.sub_evidence = self.create_subscription(
            ObjectEvidence, input_topic, self._on_evidence, 10
        )

        self.get_logger().info(
            f'[AFFORDANCE] listening on {input_topic}, publishing {output_topic}, '
            f'loaded {len(self.mapping)} object type mappings'
        )

    def _load_mapping(self, path: str) -> Dict[str, Dict[str, object]]:
        with open(path, 'r', encoding='utf-8') as stream:
            raw = yaml.safe_load(stream) or {}
        object_types = raw.get('object_types', {})
        mapping = {}
        for object_type, item in object_types.items():
            mapping[str(object_type)] = {
                'affordances': [str(value) for value in item.get('affordances', [])],
                'risk_level': str(item.get('risk_level', 'low')),
            }
        return mapping

    def _on_evidence(self, msg: ObjectEvidence):
        annotated = ObjectEvidence()
        annotated.object_id = msg.object_id
        annotated.object_type = msg.object_type
        annotated.source_robot = msg.source_robot
        annotated.source_sensor = msg.source_sensor
        annotated.confidence = msg.confidence
        annotated.pose = msg.pose
        annotated.verified = msg.verified
        annotated.affordances = self._merge_affordances(
            list(msg.affordances), msg.object_type, msg.object_id
        )
        annotated.risk_level = self._risk_level(msg.risk_level, msg.object_type)
        annotated.stamp = msg.stamp

        self.pub_evidence.publish(annotated)
        self.get_logger().info(
            f'[AFFORDANCE] {annotated.object_type}:{annotated.object_id} -> '
            f'{list(annotated.affordances)} risk={annotated.risk_level}'
        )

    def _merge_affordances(
        self, existing: List[str], object_type: str, object_id: str
    ) -> List[str]:
        additions = self.mapping.get(object_type, {}).get('affordances', [])

        # Keep connector_plug narrower than generic connector; the base keeps inspect.
        if object_id == 'connector_plug':
            additions = ['insert']

        merged = []
        for value in existing + list(additions):
            if value and value not in merged:
                merged.append(value)
        return merged

    def _risk_level(self, existing: str, object_type: str) -> str:
        if existing:
            return existing
        return str(self.mapping.get(object_type, {}).get('risk_level', 'low'))


def main(args=None):
    rclpy.init(args=args)
    node = AffordanceNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
