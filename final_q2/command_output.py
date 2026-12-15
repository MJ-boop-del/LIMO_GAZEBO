import math
import time

import rclpy
from ackermann_msgs.msg import AckermannDrive
from geometry_msgs.msg import Twist
from rclpy.node import Node

TWIST_TOPIC = '/cmd_vel'
ACK_TOPIC = '/limo/ack_cmd'
TYPES = {
    TWIST_TOPIC: 'geometry_msgs/msg/Twist',
    ACK_TOPIC: 'ackermann_msgs/msg/AckermannDrive',
}
COMMAND_TIMEOUT = 0.30


def driver_topic(node, driver_name):
    matches = []
    for topic, message_type in TYPES.items():
        for endpoint in node.get_subscriptions_info_by_topic(topic):
            name = endpoint.node_namespace.rstrip('/') + '/' + endpoint.node_name
            if name == driver_name and endpoint.topic_type == message_type:
                matches.append(topic)
    return matches[0] if len(matches) == 1 else None


def to_ack(command):
    result = AckermannDrive()
    result.speed = float(command.linear.x)
    if abs(result.speed) > 0.01:
        angle = math.atan(0.20 * command.angular.z / result.speed)
        result.steering_angle = max(-0.40, min(0.40, angle))
    return result


class CommandOutput(Node):
    def __init__(self):
        super().__init__('q2_command_output')
        self.driver_name = self.declare_parameter('driver_node', '/limo/limo_base').value
        self.output = None
        self.create_subscription(Twist, '/q2/drive_cmd', self.receive, 10)
        self.topic = None
        self.command = None
        self.received_at = 0.0
        self.link_ok = False
        self.create_timer(0.25, self.check_link)
        self.create_timer(0.05, self.publish_output)
        self.get_logger().info(f'Waiting for one command input on {self.driver_name}')

    def check_link(self):
        candidate = driver_topic(self, self.driver_name)
        if self.topic is None:
            if candidate is not None:
                self.topic = candidate
                message_type = AckermannDrive if candidate == ACK_TOPIC else Twist
                self.output = self.create_publisher(message_type, candidate, 10)
                self.link_ok = True
                self.get_logger().info(f'Driver output selected: {candidate}')
            return
        if self.link_ok and candidate != self.topic:
            self.link_ok = False
            self.command = None
            self.get_logger().error('Driver input changed or disappeared. Stop and restart preparation.')

    def receive(self, command):
        if self.link_ok and math.isfinite(command.linear.x) and math.isfinite(command.angular.z):
            self.command = command
            self.received_at = time.monotonic()
        else:
            self.command = None

    def publish_output(self):
        if self.topic is None:
            return
        command = self.command
        if not self.link_ok or command is None or time.monotonic() - self.received_at > COMMAND_TIMEOUT:
            command = Twist()
        self.output.publish(to_ack(command) if self.topic == ACK_TOPIC else command)


def main():
    rclpy.init()
    node = CommandOutput()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            node.command = None
            node.publish_output()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
