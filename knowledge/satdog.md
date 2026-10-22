# SatDog: the robot dog project

SatDog is a quadruped (four-legged) robot dog being built by the same student team that built KAIRA.
It runs entirely on board on an NVIDIA Jetson computer (a Jetson Nano for testing, a Jetson Orin as
the target), and carries an RGB-D (colour and depth) camera and a Lidar sensor.

## Body
- Each leg has two joints in a parallelogram arrangement; the front legs have an extra sideways joint.

## What it is being built to do
- Map its surroundings and navigate on its own (SLAM and the ROS 2 Nav2 navigation stack).
- Talk to people completely offline: speech recognition, a local language model and speech
  synthesis all run on the robot, and you can interrupt it while it talks.
- Take voice commands such as "go to" a place or "follow" someone.
- Recognise faces, and follow objects using TAPNet point tracking.
- Climb stairs, using a walking policy trained with reinforcement learning in simulation.

## How the work is split
- ROS team: sensor drivers, the robot model, mapping, navigation, motor control and system bringup.
- Voice agent: speech in, speech out and voice commands.
- Computer vision: object tracking and face recognition.
- Reinforcement learning: the walking and stair-climbing controller.
- DevOps: setting up the Jetson, remote access and measuring resource use.

SatDog is still being built; it is not finished yet.
