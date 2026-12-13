#!/usr/bin/env python3
"""LIMO PRO Twist-to-Ackermann bridge from the lab manual, Appendix B."""

import math

import rclpy
from ackermann_msgs.msg import AckermannDrive
from geometry_msgs.msg import Twist
from rclpy.node import Node

WHEELBASE_M = 0.20
MAX_STEERING_RAD = 0.40


class CmdVelToAck(Node):
    def __init__(self):
        super().__init__('cmd_vel_to_ack')
        self.publisher = self.create_publisher(AckermannDrive, '/limo/ack_cmd', 10)
        self.subscription = self.create_subscription(Twist, '/cmd_vel', self.on_twist, 10)

    def on_twist(self, twist: Twist) -> None:
        speed = twist.linear.x
        yaw_rate = twist.angular.z

        if abs(speed) > 0.01:
            steering = math.atan(WHEELBASE_M * yaw_rate / speed)
        else:
            steering = MAX_STEERING_RAD * max(-1.0, min(1.0, yaw_rate))

        command = AckermannDrive()
        command.speed = float(speed)
        command.steering_angle = float(max(-MAX_STEERING_RAD, min(MAX_STEERING_RAD, steering)))
        self.publisher.publish(command)


def main() -> None:
    rclpy.init()
    node = CmdVelToAck()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
