"""
vision_utils.py - Utility functions for computer-vision processing.
"""

import cv2
import numpy as np
from typing import Tuple, List, Optional


def resize_frame(frame, width=224, height=224):
    return cv2.resize(frame, (width, height))


def normalize_frame(frame):
    return frame.astype(np.float32) / 255.0


def bgr_to_rgb(frame):
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


def rgb_to_bgr(frame):
    return cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)


def euclidean_distance(point_a, point_b):
    return float(np.linalg.norm(np.array(point_a) - np.array(point_b)))


def compute_ear(eye_landmarks):
    """Eye Aspect Ratio from 6 landmarks."""
    p1, p2, p3, p4, p5, p6 = eye_landmarks
    vertical_1 = euclidean_distance(p2, p6)
    vertical_2 = euclidean_distance(p3, p5)
    horizontal = euclidean_distance(p1, p4)
    if horizontal == 0:
        return 0.0
    return (vertical_1 + vertical_2) / (2.0 * horizontal)


def compute_mar(mouth_landmarks):
    """
    Mouth Aspect Ratio from 4 inner-lip landmarks.
    Order: [left_corner(78), upper_centre(13), lower_centre(14), right_corner(308)]
    Closed ~ 0.03-0.08 | Talking ~ 0.10-0.18 | Yawn ~ 0.22+
    """
    left, top, bottom, right = mouth_landmarks
    vertical   = euclidean_distance(top, bottom)
    horizontal = euclidean_distance(left, right)
    if horizontal == 0:
        return 0.0
    return vertical / horizontal


def draw_text(frame, text, position, colour=(0, 0, 255), font_scale=0.7, thickness=2):
    cv2.putText(frame, text, position, cv2.FONT_HERSHEY_SIMPLEX,
                font_scale, colour, thickness, cv2.LINE_AA)
    return frame


def draw_bounding_box(frame, bbox, colour=(0, 255, 0), thickness=2):
    x, y, w, h = bbox
    cv2.rectangle(frame, (x, y), (x + w, y + h), colour, thickness)
    return frame


def draw_landmarks(frame, landmarks, colour=(0, 255, 255), radius=2):
    for (x, y) in landmarks:
        cv2.circle(frame, (x, y), radius, colour, -1)
    return frame


def detect_faces_haar(frame,
                      cascade_path=cv2.data.haarcascades + "haarcascade_frontalface_default.xml",
                      scale_factor=1.1, min_neighbours=5):
    cascade = cv2.CascadeClassifier(cascade_path)
    grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = cascade.detectMultiScale(grey, scaleFactor=scale_factor,
                                     minNeighbors=min_neighbours, minSize=(30, 30))
    if len(faces) == 0:
        return []
    return [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces]


def crop_face_roi(frame, bbox, padding=10):
    x, y, w, h = bbox
    h_img, w_img = frame.shape[:2]
    x1 = max(0, x - padding)
    y1 = max(0, y - padding)
    x2 = min(w_img, x + w + padding)
    y2 = min(h_img, y + h + padding)
    roi = frame[y1:y2, x1:x2]
    if roi.size == 0:
        return None
    return roi