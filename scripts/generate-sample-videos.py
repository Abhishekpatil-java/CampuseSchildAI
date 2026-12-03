from pathlib import Path

import cv2
import numpy as np


OUTPUT = Path(__file__).resolve().parents[1] / "storage" / "sample_videos"
WIDTH, HEIGHT, FPS, FRAMES = 640, 360, 12, 144


def draw_person(frame, center_x, ground_y, scale, color, phase):
    head_radius = max(8, int(11 * scale))
    head_y = ground_y - int(112 * scale)
    cv2.ellipse(frame, (center_x, head_y), (head_radius, head_radius), 0, 0, 360, color, -1, cv2.LINE_AA)

    shoulder_y = ground_y - int(91 * scale)
    hip_y = ground_y - int(47 * scale)
    torso_width = int(23 * scale)
    cv2.line(frame, (center_x, shoulder_y), (center_x, hip_y), color, max(5, int(10 * scale)), cv2.LINE_AA)

    stride = int(np.sin(phase) * 13 * scale)
    arm_swing = int(np.sin(phase + 1.2) * 10 * scale)
    cv2.line(frame, (center_x, shoulder_y + 4), (center_x - int(19 * scale) - arm_swing, ground_y - int(56 * scale)), color, max(4, int(7 * scale)), cv2.LINE_AA)
    cv2.line(frame, (center_x, shoulder_y + 4), (center_x + int(19 * scale) + arm_swing, ground_y - int(56 * scale)), color, max(4, int(7 * scale)), cv2.LINE_AA)
    cv2.line(frame, (center_x, hip_y), (center_x - int(12 * scale) + stride, ground_y), color, max(5, int(8 * scale)), cv2.LINE_AA)
    cv2.line(frame, (center_x, hip_y), (center_x + int(12 * scale) - stride, ground_y), color, max(5, int(8 * scale)), cv2.LINE_AA)
    cv2.line(frame, (center_x - torso_width, ground_y + 1), (center_x + torso_width, ground_y + 1), (75, 77, 76), 2, cv2.LINE_AA)


def make_frame(index, crowd=False):
    frame = np.full((HEIGHT, WIDTH, 3), (222, 229, 224), dtype=np.uint8)
    horizon = 240
    cv2.rectangle(frame, (0, horizon), (WIDTH, HEIGHT), (174, 185, 176), -1)
    cv2.rectangle(frame, (0, horizon - 22), (WIDTH, horizon), (202, 211, 201), -1)
    cv2.line(frame, (0, horizon), (WIDTH, horizon), (133, 148, 135), 2)
    for x in range(25, WIDTH, 85):
        cv2.rectangle(frame, (x, 85), (x + 42, horizon - 23), (190, 202, 193), -1)
        cv2.rectangle(frame, (x + 9, 104), (x + 16, 145), (150, 170, 155), -1)
        cv2.rectangle(frame, (x + 25, 104), (x + 32, 145), (150, 170, 155), -1)
    for x in range(20, WIDTH, 48):
        cv2.line(frame, (x, HEIGHT), (int(WIDTH / 2 + (x - WIDTH / 2) * .32), horizon), (157, 168, 158), 1)
    cv2.putText(frame, "SYNTHETIC TEST FOOTAGE - NO REAL PEOPLE", (16, 25), cv2.FONT_HERSHEY_SIMPLEX, .48, (42, 67, 50), 1, cv2.LINE_AA)
    cv2.putText(frame, "CampusShield AI upload and inference sample", (16, 46), cv2.FONT_HERSHEY_SIMPLEX, .4, (60, 78, 64), 1, cv2.LINE_AA)

    colors = [(76, 105, 183), (174, 102, 54), (76, 133, 99), (143, 81, 135), (55, 121, 160), (151, 133, 63)]
    count = 10 if crowd else 4
    spacing = WIDTH // (count + 1)
    for person in range(count):
        base_x = spacing * (person + 1)
        x = int((base_x + index * (0.45 + person * .025)) % (WIDTH + 70) - 35)
        scale = .95 if crowd else 1.25
        ground = 345 - (person % 2) * 10
        draw_person(frame, x, ground, scale, colors[person % len(colors)], index * .15 + person)
    return frame


def write_video(path: Path, fourcc: str, crowd: bool):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*fourcc), FPS, (WIDTH, HEIGHT))
    if not writer.isOpened():
        raise RuntimeError(f"OpenCV could not open the {fourcc} encoder for {path.name}")
    try:
        for frame_index in range(FRAMES):
            writer.write(make_frame(frame_index, crowd=crowd))
    finally:
        writer.release()


def transcode_opencv_sample():
    source = OUTPUT / "opencv_pedestrians.avi"
    if not source.is_file():
        return
    capture = cv2.VideoCapture(str(source))
    fps = capture.get(cv2.CAP_PROP_FPS) or 25
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    destination = OUTPUT / "opencv_pedestrians.mp4"
    writer = cv2.VideoWriter(str(destination), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    if not writer.isOpened():
        capture.release()
        raise RuntimeError("OpenCV could not open the MP4 encoder for opencv_pedestrians.mp4")
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            writer.write(frame)
    finally:
        capture.release()
        writer.release()


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    transcode_opencv_sample()
    write_video(OUTPUT / "synthetic_walkers.avi", "MJPG", crowd=False)
    write_video(OUTPUT / "synthetic_crowd.mp4", "mp4v", crowd=True)
    paths = [*OUTPUT.glob("synthetic_*"), *OUTPUT.glob("opencv_pedestrians.*")]
    for path in sorted(paths):
        capture = cv2.VideoCapture(str(path))
        ok, frame = capture.read()
        capture.release()
        if not ok or frame is None:
            raise RuntimeError(f"Generated video failed OpenCV decode check: {path.name}")
        print(f"Verified {path.name} ({path.stat().st_size:,} bytes; OpenCV decode OK)")
    print("These clips are synthetic format/pipeline samples; they do not contain real people or guarantee AI detections.")


if __name__ == "__main__":
    main()
