# Evidence — DexHand021 S integrated camera and its intrinsics, 2026-12-10

> Status: **one bench session on the owner's workstation.** It identifies the
> camera that ships with the hand, records the formats it exposes, and measures
> its intrinsics from 21 views. It does not claim that the camera is aligned
> with any arm frame, that it is calibrated at other resolutions, or that the
> vendor's 76° figure is wrong — only what this unit did.

## 1. Scope

The DexHand021 S product sheet lists "angle and vision sensing" as standard and
a 5 MP camera (manual V1.7 §4.2, added 2026-04-09). Nothing about how the image
leaves the hand is published: the only electrical connector documented is a
9 mm 6-pin aviation plug carrying power plus CAN FD / RS485, with no video pin.
This session answers the two questions the manual leaves open for this unit —
**is the camera present and does it enumerate**, and **what are its optical
parameters** — and nothing else.

## 2. Bench setup

| Item | Value |
|---|---|
| Host | Lenovo Legion R9000P, Ubuntu, kernel 7.0.0-44-generic |
| Arm | AgileX PiPER X on `can0` (candleLight `1d50:606f`, classic CAN 2.0B, 1 Mbit/s) |
| Hand | DexRobot DexHand021 S on CH4 of a KCAN-USB X4 (`395e:0020`, `kcan` driver) |
| Camera | mounted on the hand, which is mounted on the arm flange |
| Target | printed checkerboard, 12 × 9 squares of 20 mm (11 × 8 inner corners) |

The arm and the hand are independent links: the arm bus is classic CAN and the
hand bus is CAN FD on a different adapter. Moving the arm does not touch the
hand link or its traffic.

## 3. Identification

The camera enumerates as a standard UVC device, not a vendor-private protocol:

| Field | Value |
|---|---|
| USB ID | `1e45:8022` "Generic USB camera" |
| USB serial | `200901010001` |
| Driver | `uvcvideo`, UVC 1.00 |
| Nodes | `/dev/video0` (capture), `/dev/video1` (UVC metadata), `/dev/media0` |
| Link | USB 2.0 high speed, 480 Mbit/s |

The device must be enumerated before anything else can be measured: an earlier
attempt with the cable in a dock port produced **zero** USB events and zero
kernel messages. Once plugged into a working port the device appeared
immediately and `uvcvideo` bound to both interfaces.

Kernel note, harmless: `uvcvideo 1-2.3:1.0: UVC non compliance: permanently
disabling control 9a090d (Zoom, Absolute), due to error -5`. The camera
advertises a Zoom control it does not implement; the driver disables it and
capture is unaffected.

## 4. Formats and measured rate

Supported (from the UVC descriptors):

| Resolution | MJPEG | YUY2 |
|---|---|---|
| 2592 × 1944 (5.04 MP) | 30 fps | 3 fps |
| 2560 × 1440 | 30 fps | 3 fps |
| 2048 × 1536 | 30 fps | 3 fps |
| 1920 × 1080 | 30 fps | 5 fps |
| 1600 × 1200 | 30 fps | 5 fps |
| 1280 × 720 | 30 fps | 10 fps |
| 640 × 480 | 30 fps | 30 fps |

Measured at 2592 × 1944 MJPEG: **30.7 fps** over 45 frames; a single frame is
about 780 kB. The 5.04 MP count matches the manual's 500 W.

**Auto-exposure takes about 0.5 s to settle.** The first frames after opening
the device are near black (mean brightness 10/255, reaching 107/255 once
settled). Any capture path must discard roughly the first 15 frames; a script
that grabs one frame immediately will conclude the camera is broken.

The image is delivered **rotated 90°**: rotating the frame 90° counter-clockwise
gives an upright scene.

## 5. Confirming the camera is on the arm

Before calibrating, the camera was confirmed to be carried by the `can0` arm and
not a separate fixture: the arm was moved 5° on J1 and the frame-to-frame
grayscale correlation against the pre-move image dropped from 0.941 to **0.013**.

## 6. Pose generation and what was sent

Intrinsics need views, and the only positioner available was the arm. The arm
was taken over for the duration of each capture and released afterwards.

| Step | Frame sent | Payload |
|---|---|---|
| control mode | `0x151` | `01 01 06 00 00 00` — CAN command mode, MOVE J, 6 % speed |
| enable | `0x471` | `FF 02` — all joint motors enable |
| joint targets | `0x155` / `0x156` / `0x157` | two big-endian int32 per frame, unit 0.001° |
| release | `0x471` then `0x151` | `FF 01` disable, then `00 …` standby |

No gripper frame (`0x159`), no Cartesian frame (`0x152`–`0x154`) and no MIT
frame (`0x15A`–`0x15F`) was sent. Motion was ramped in 24 steps per pose at
about 20 Hz, and every step re-read `0x2A1`; `arm_status` stayed `0x00`
throughout both sessions, so no fault or limit flag was raised.

27 commanded poses, **21 captured** (the other 6 put the board outside the
frame and were skipped automatically):

- round 1: J1 ±8°, J5 ±5°, J6 ±20°
- round 2: J1 ±6°, J2 ±4°, J5 ±8°, J6 ±15° and combinations

`J6` toward −20° was **stopped by the controller's own limit** at −106.3°
(−97.3° − 9°): the reported angle stopped tracking the command and no error was
raised. The commanded travel limits of this unit are still unread; the arm
profile remains the declaration-only record.

After both sessions the arm returned to its starting pose and was left in the
`ctrl_mode = 0x02` teaching mode it was found in, with the drivers enabled
(`0x261` status byte `0x40`). A 2 s sample after release showed no sag.

## 7. Result

21 views, 88 corners each, `cv2.calibrateCameraExtended` with `CV_CALIB_FIX_K3`:

| Parameter | Value |
|---|---|
| RMS reprojection error | **0.529 px** |
| fx | 2223.9 ± 17.8 px |
| fy | 2196.5 ± 7.4 px |
| cx | 1245.6 ± 3.1 px |
| cy | 1057.2 ± 28.5 px |
| k1, k2 | −0.0436, +0.0369 |
| p1, p2 | +0.0001, −0.0037 |
| k3 | fixed at 0 |

Full matrices, per-view residuals and per-view poses are in
[calibration.json](calibration.json).

Measured field of view at 2592 × 1944:

| Axis | Measured | Manual |
|---|---|---|
| horizontal | 60.46° | — |
| vertical | 47.74° | — |
| diagonal | 72.14° | 76° |

The manual's 76° is therefore best read as the **lens' nominal diagonal
figure**, not the horizontal field of view of this stream: the measured
diagonal is 3.9° short of it and the horizontal is 15.5° short.

Distortion is small — the largest correction at a frame corner is 9.3 px — and
`getOptimalNewCameraMatrix(alpha=1)` gives fx 2193.0 / fy 2157.2 / cx 1234.6 /
cy 1056.8.

## 8. Caveats

1. `cy` carries ±28.5 px. Every view came from small arm rotations inside one
   distance band, so the principal point is the weakly constrained parameter.
   Tilting the board itself, or moving the camera through a wider range, would
   tighten it.
2. `fx` and `fy` differ by 1.2 %. The module is not pixel-square; both are
   recorded instead of being averaged into one number.
3. The numbers apply to 2592 × 1944 only. Another resolution needs K scaled by
   the width/height ratio; the distortion coefficients are resolution
   independent only after that scaling.
4. No extrinsic calibration was attempted: no arm flange → optical frame
   transform is claimed, and no `camera_link`/`optical_frame` name is asserted.
5. The board's square size (20 mm) was supplied by the owner and is not
   independently measured; it scales `tvec` only, not K or the distortion.

## 9. Not committed

The 21 captured frames (JPEG, about 1 MB each), the 21 corner arrays and the
camera preview images stay in the working tree under `/tmp/calib2/`. This
repository carries no images, recordings or weights; only the numbers above and
`calibration.json` are committed.

## 10. How to use it

```python
import json, cv2, numpy as np
cal = json.load(open("evidence/20261210_hand_camera/calibration.json"))
K = np.array(cal["result"]["K"], float)
d = np.array(cal["result"]["distortion_k1_k2_p1_p2_k3"], float)
frame = cv2.undistort(frame, K, d)   # only valid at 2592x1944
```

Capture, not control: open `/dev/video0` with MJPG at 2592 × 1944, discard the
first ~15 frames for auto-exposure, and rotate 90° counter-clockwise for an
upright image.
