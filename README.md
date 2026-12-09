# Arduino-ROS

Arduino-ROS provides shared micro-ROS lifecycle, publishers, subscribers, and robot message helpers for ESP32 Arduino firmware. It is used by both Indoor and Outdoor robots; robot-specific pin assignments, speed limits, and calibration remain in firmware.

[Doxygen API reference](https://nono-robotics.github.io/arduino-ros/) · [Coverage report](https://nono-robotics.github.io/arduino-ros/coverage/) · [License](LICENSE)

## Contents

- [Requirements and installation](#requirements-and-installation)
- [How a node runs](#how-a-node-runs)
- [Transport configuration](#transport-configuration)
- [API overview](#api-overview)
- [Examples](#examples)
- [Build and tests](#build-and-tests)
- [Troubleshooting](#troubleshooting)

\anchor requirements-and-installation
## Requirements and installation

- ESP32, Arduino framework, PlatformIO, and a ROS 2 Humble micro-ROS Agent reachable over configured Wi-Fi or serial transport.
- PlatformIO micro-ROS integration compatible with the selected ESP32 board and transport.
- `arduino-commons` is a dependency for shared data types, sensors, and motor utilities. PlatformIO resolves declared library dependencies; if configuring dependencies manually, add both libraries.

Example `platformio.ini` (adapt board and transport settings to the firmware):

```ini
[env:esp32dev]
platform = espressif32
board = esp32dev
framework = arduino
board_microros_distro = humble
lib_deps =
  https://github.com/adrianmarino/arduino-ros
```

Configure the micro-ROS Agent endpoint and the `board_microros_transport` setting for your PlatformIO micro-ROS package. The Wi-Fi example below also enables this library's `USE_WIFI_TRANSPORT` path.

\anchor how-a-node-runs
## How a node runs

Create and initialize the node once in `setup()`. Create publishers and subscribers after `setup()` has initialized the node and executor. Call `update()` on every pass through `loop()` so incoming callbacks run and connection health is monitored.

```mermaid
sequenceDiagram
    participant FW as ESP32 firmware
    participant NM as RosNodeManager
    participant Agent as micro-ROS Agent
    participant Exec as Executor callbacks
    FW->>NM: setup() once
    NM->>Agent: connect and initialize node
    loop every loop()
      FW->>NM: update()
      NM->>Exec: spin and dispatch messages
      Exec-->>FW: invoke subscriber callback
      NM->>Agent: monitor session
    end
```

`setup()` returns the same manager pointer for convenient chaining. Its first connection is bounded; a missing Agent or lost connection can cause the ESP32 to restart, as documented in [`RosNodeManager`](include/RosNodeManager.h). Do not add blocking delays to `loop()`; call `update()` frequently.

\anchor transport-configuration
## Transport configuration

### Wi-Fi

Configure PlatformIO transport and define the Wi-Fi build flag. `RosNodeManager` uses the Wi-Fi connection manager and configuration portal.

```ini
board_microros_transport = wifi
build_flags = -DUSE_WIFI_TRANSPORT
```

### Serial

Use the PlatformIO micro-ROS serial transport and omit `USE_WIFI_TRANSPORT`. Set the Agent-side serial connection and baud rate consistently with firmware; manager default baud rate is `921600`.

\anchor api-overview
## API overview

| Area | Types | Role |
|---|---|---|
| Lifecycle | `RosNodeManager` | Owns node, allocator, executor, connection checks, optional clock sync |
| Basic publishers | `StringPublisher`, `IntPublisher`, `FloatPublisher`, `FloatArrayPublisher` | `std_msgs` string, integer, float, and float-array messages |
| Sensor publishers | `IMUPublisher`, `GPSPublisher` | `sensor_msgs/Imu` and `sensor_msgs/NavSatFix` |
| Motion input | `RosTwistSubscriber` | Receives `geometry_msgs/Twist` commands, commonly `/cmd_vel` |
| Boolean command input | `BoolSubscriber` | Receives `std_msgs/Bool` commands through a typed callback |
| Float command input | `Float32Subscriber` | Receives `std_msgs/Float32` commands through a typed callback |
| Wheel feedback input | `WheelSpeedsSubscriber` | Validates six-element `Float32MultiArray` and provides typed `WheelSpeeds` |
| Odometry | `DifferentialRobotOdometryPublisher`, `Vector3StampedPublisher` | Publishes odometry state or stamped vectors |
| Utilities | `Logger`, `MicroRosTimeUtils` | Serial/ROS logging and Agent time synchronization |

`ArduinoRos.h` is the umbrella include for most APIs. Include `BoolSubscriber.h`, `Float32Subscriber.h`, and `WheelSpeedsSubscriber.h` explicitly; those headers are not currently included by the umbrella. `BoolSubscriber` invokes its callback with a `const std_msgs__msg__Bool &`; `Float32Subscriber` uses a `const std_msgs__msg__Float32 &`. `WheelSpeedsSubscriber` accepts exactly six finite float values, in order: left average, right average, front-left, front-right, back-left, back-right. Its fault callback runs on null, wrong-size, or non-finite input. The `WheelSpeeds` type comes from `arduino-commons` and uses rad/s.

ROS graph ownership flows one direction: firmware creates ROS entities from the initialized node/executor; callbacks update application state; `loop()` services the executor.

\anchor examples
## Examples

### Minimal lifecycle and `/cmd_vel` subscriber

This example only records the latest command. Connect a calibrated controller before applying commands to a real robot.

```cpp
#include <Arduino.h>
#include "ArduinoRos.h"

RosNodeManager nodeManager("robot_node");
RosTwistSubscriber *twistSub;
volatile float targetLinearMps = 0.0F;
volatile float targetAngularRadps = 0.0F;

void onCmdVel(geometry_msgs__msg__Twist *twist) {
  if (twist == nullptr) return;
  targetLinearMps = twist->linear.x;
  targetAngularRadps = twist->angular.z;
}

void setup() {
  nodeManager.setup();
  twistSub = new RosTwistSubscriber(
      nodeManager.getNode(), nodeManager.getExecutor(), "/cmd_vel", onCmdVel);
}

void loop() {
  nodeManager.update();
  // Use latest targets in nonblocking control logic.
}
```

The subscriber stores callback registration internally. Keep the subscriber alive for the node lifetime. In application firmware, keep all entity creation in `setup()` and use project ownership conventions for its lifetime; never allocate publishers/subscribers per message or per loop iteration.

### Boolean command subscriber

`BoolSubscriber` dispatches `std_msgs/Bool` messages to a typed callback. Keep the callback limited to updating application state; enforce motor, actuator, or safety policies in the firmware that owns the hardware.

```cpp
#include <Arduino.h>
#include <BoolSubscriber.h>
#include <RosNodeManager.h>

RosNodeManager nodeManager("cutting_node");
BoolSubscriber *cuttingCommand;
bool cuttingRequested = false;

void onCuttingCommand(const std_msgs__msg__Bool &message) {
  cuttingRequested = message.data;
}

void setup() {
  nodeManager.setup();
  cuttingCommand = new BoolSubscriber(
      nodeManager.getNode(), nodeManager.getExecutor(),
      "cutting_system/command/on_off", onCuttingCommand);
}

void loop() {
  nodeManager.update();
  // Apply cuttingRequested through the firmware's safety controller.
}
```

### Basic publisher

The publisher adapter wraps a `MicroRosPublisher`; construct both once after node setup. Use a timer or elapsed-time check to control publish rate without blocking executor servicing.

```cpp
#include <Arduino.h>
#include "ArduinoRos.h"

RosNodeManager nodeManager("status_node");
FloatPublisher *batteryPublisher;
uint32_t lastPublishMs = 0;

void setup() {
  nodeManager.setup();
  batteryPublisher = new FloatPublisher(
      MicroRosPublisher::createFloat(nodeManager.getNode(), "/battery/voltage"));
}

void loop() {
  nodeManager.update();
  const uint32_t now = millis();
  if (now - lastPublishMs >= 1000) {
    lastPublishMs = now;
    batteryPublisher->publish(12.4F); // Replace with measured voltage.
  }
}
```

`MicroRosPublisher::createInt`, `createFloat`, `createFloatArray`, and `createString` accept node, topic, optional minimum interval in milliseconds, and optional reliable-QoS flag. `StringPublisher` and `FloatArrayPublisher` own message memory; keep them alive as long as they publish.

### IMU and GPS publishing

Pass the initialized allocator and node. Populate data using the shared `IMUData`/`GPSData` contract from `arduino-commons`; sensor driver units and covariance must reflect the actual sensor configuration.

```cpp
#include <Arduino.h>
#include "ArduinoRos.h"

RosNodeManager nodeManager("sensor_node");
IMUPublisher *imuPublisher;
GPSPublisher *gpsPublisher;
IMUData imuData;
GPSData gpsData;

void setup() {
  nodeManager.setup();
  imuPublisher = new IMUPublisher(nodeManager.getNode(),
                                 nodeManager.getAllocator(), "/imu/data", "imu_link");
  gpsPublisher = new GPSPublisher(nodeManager.getNode(),
                                  nodeManager.getAllocator(), "/gps/fix", "gps_link");
}

void loop() {
  nodeManager.update();
  // Poll sensors without blocking, then publish when each has a fresh sample.
  // imuPublisher->publish(&imuData);
  // gpsPublisher->publish(&gpsData);
}
```

### Differential-drive state publication

`DifferentialRobotOdometry` is a state value defined by the dependency library, not an integration routine that accepts `x/y/theta`. Update it with the four wheel angular speeds, then publish that state.

```cpp
#include <Arduino.h>
#include "ArduinoRos.h"

RosNodeManager nodeManager("wheel_node");
DifferentialRobotOdometryPublisher *odomPublisher;
DifferentialRobotOdometry odometry;
FourWheelAngularSpeed wheelSpeeds;

void setup() {
  nodeManager.setup();
  odomPublisher = new DifferentialRobotOdometryPublisher(
      nodeManager.getNode(), "/wheel/odometry", "base_link");
}

void loop() {
  nodeManager.update();
  // Replace values with encoder measurements in rad/s.
  wheelSpeeds.updateFrom(1.0F, 1.0F, 1.0F, 1.0F);
  odometry.updateFrom(wheelSpeeds);
  odomPublisher->publish(odometry);
}
```

### Wheel-speed subscription

The source topic must publish a six-element `std_msgs/msg/Float32MultiArray` with the ordering documented above. Subscriber currently dispatches through a single static instance; use one instance per firmware process.

```cpp
#include <Arduino.h>
#include "ArduinoRos.h"
#include "WheelSpeedsSubscriber.h"

RosNodeManager nodeManager("movement_node");
WheelSpeedsSubscriber *wheelSpeedsSub;

void onWheelSpeeds(const WheelSpeeds &speeds) {
  // Values are angular velocities in rad/s.
  Serial.printf("left %.3f, right %.3f\n",
                speeds.getAverageLeftWInRad(), speeds.getAverageRightWInRad());
}

void onWheelSpeedFault() {
  // Treat malformed data as invalid feedback; safe response belongs to firmware.
}

void setup() {
  Serial.begin(115200);
  nodeManager.setup();
  wheelSpeedsSub = new WheelSpeedsSubscriber(
      nodeManager.getNode(), nodeManager.getExecutor(), "/wheel/speeds",
      onWheelSpeeds, onWheelSpeedFault);
}

void loop() {
  nodeManager.update();
}
```

The `RosNodeManager` constructor's arguments differ when `USE_WIFI_TRANSPORT` is defined because Wi-Fi options precede the common arguments. Prefer defaults unless firmware has concrete reason to configure executor capacity or timing; ensure capacity covers every registered subscription.

\anchor build-and-tests
## Build and tests

Compile the included PlatformIO example:

```sh
cd examples/basic_test
pio run
```

Run host-native regression tests (mock-backed; no ESP32 hardware or live Agent):

```sh
pio test -e native
commands/regression-test
```

The regression command prints coverage and creates `coverage/index.html`. Native tests do not validate transport connectivity, ROS graph interoperability, electrical IO, or sensor/motor integration; validate these on the intended hardware before deployment.

### ESP32 micro-ROS build cache and timestamps

PlatformIO caches the compiled micro-ROS static library separately from the
firmware. Updating the ESP32 platform, Arduino framework, or compiler does not
necessarily rebuild that library. If the cached library and the firmware use
different definitions of `struct timespec`, they can disagree about where the
seconds and nanoseconds returned by `clock_gettime` are stored.

This occurred in the Outdoor wheel encoder firmware: `/robot_w` arrived at
approximately 20 Hz, but its timestamp repeated for a full second. The locally
compiled micro-ROS client expected a 32-bit seconds field; the linked ESP32
clock implementation wrote a 64-bit field. As a result, the client read the
wrong part of the clock structure as nanoseconds. The wheel odometry node uses
those timestamps, so this can produce incorrect velocities and movement in
jumps. A clean, isolated rebuild produced a client with the expected clock
layout. It still needs verification on the flashed device.

The `micro_ros_platformio` dependency is pinned to a Git commit. Firmware
projects that include `platformio_scripts/normalize_micro_ros_flags.py` as a
PlatformIO pre-script also check the ESP32 micro-ROS cache before dependency
processing. If an existing archive cannot be verified, or its CMake cache lacks
the current ESP32 SDK headers, the build stops with instructions to rebuild.
This applies to every project using that shared pre-script, including Indoor
projects. It does not change firmware already installed on a device.

After changing the ESP32 platform, framework, or toolchain, run these commands
from **each affected firmware project** before compiling or uploading:

```sh
pio run -t clean_microros
pio run
```

The `clean_microros` target removes the micro-ROS build and library cache; a
full rebuild may need network access. Do not substitute `clean_libmicroros`:
removing only the archive can leave old CMake configuration behind. The check
detects the observed header mismatch; it cannot prove compatibility across all
SDK and toolchain combinations. PlatformIO `file://` dependencies, including
local `arduino-ros` and `arduino-commons` checkouts, still follow the revisions
present on disk. The pin does not freeze every transitive source dependency.

After review and flashing, validate each affected device against the mini PC's
clock. For the Outdoor wheel controller, inspect several `/robot_w` messages
and confirm their header timestamps advance at approximately the publication
interval rather than repeating for a second:

```sh
ros2 topic hz /robot_w
ros2 topic echo /robot_w --field header --qos-reliability best_effort
```

Observe the offset between message timestamps and the host clock over time,
including after a reconnect or device restart. A short sample showing advancing
timestamps does not rule out gradual clock drift. Repeat the same checks on
`/imu/data` for the IMU; its ESP32 has an independent clock. Use each firmware
project's documented upload and service procedures, and physically validate
navigation after any change.

\anchor troubleshooting
## Troubleshooting

| Symptom | Check |
|---|---|
| Node never connects | Agent running/reachable, transport setting, Wi-Fi portal or serial device/baud |
| Callback never runs | Topic name and message type match, executor has enough handles, `update()` runs continuously |
| Node restarts | `RosNodeManager` connection watchdog; inspect Agent and transport logs |
| Build cannot find message/type headers | Confirm `board_microros_distro`, PlatformIO micro-ROS package, and dependency installation |
