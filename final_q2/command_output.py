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
MIN_SPEED_FOR_YAW_GAIN = 0.03


def driver_topic(node, driver_name):
    matches = []
    for topic, message_type in TYPES.items():
        for endpoint in node.get_subscriptions_info_by_topic(topic):
            name = endpoint.node_namespace.rstrip('/') + '/' + endpoint.node_name
            if name == driver_name and endpoint.topic_type == message_type:
                matches.append(topic)
    return matches[0] if len(matches) == 1 else None


def to_ack(command, max_steering_angle):
    result = AckermannDrive()
    result.speed = float(command.linear.x)
    if abs(result.speed) > 0.01:
        angle = math.atan(0.20 * command.angular.z / result.speed)
        result.steering_angle = max(-max_steering_angle, min(max_steering_angle, angle))
    return result


class CommandOutput(Node):
    def __init__(self):
        super().__init__('q2_command_output')
        self.driver_name = self.declare_parameter('driver_node', '/limo/limo_base').value
        self.max_steering_angle = self.declare_parameter('max_steering_angle', 0.48).value
        if not 0.0 < self.max_steering_angle < math.pi / 2:
            raise ValueError('max_steering_angle must be between 0 and pi/2 radians')
        # This gain applies to the incoming Twist before either output is built.
        self.twist_yaw_gain = self.declare_parameter('twist_yaw_gain', 1.0).value
        if not math.isfinite(self.twist_yaw_gain) or self.twist_yaw_gain <= 0.0:
            raise ValueError('twist_yaw_gain must be finite and positive')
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
                self.get_logger().info(
                    f'Driver output selected: {candidate}; yaw gain: {self.twist_yaw_gain:.2f}'
                )
                if candidate == ACK_TOPIC:
                    self.get_logger().info(
                        f'Ackermann command limit: {self.max_steering_angle:.3f} rad'
                    )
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
        if self.twist_yaw_gain != 1.0 and abs(command.linear.x) >= MIN_SPEED_FOR_YAW_GAIN:
            yaw_rate = command.angular.z * self.twist_yaw_gain
            adjusted = Twist()
            if math.isfinite(yaw_rate):
                adjusted.linear = command.linear
                adjusted.angular.x = command.angular.x
                adjusted.angular.y = command.angular.y
                adjusted.angular.z = yaw_rate
            command = adjusted
        if self.topic == ACK_TOPIC:
            command = to_ack(command, self.max_steering_angle)
        self.output.publish(command)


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
