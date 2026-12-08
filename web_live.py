"""
web_live.py  -  the WEB version of the live camera (used only on the website, wavely.streamlit.app).

Why?
  On the website, app_v2.py runs on a server in the cloud. The server has NO camera, and a website is not
  allowed to move your mouse, change your volume or open your folders (browsers block this for safety).
  So on the website:
    - the camera runs in YOUR browser (streamlit-webrtc sends the video to the server and back, live)
    - the server finds the 21 hand points, the hand shape, the mode and the gesture, exactly like the app
    - the actions are only SHOWN (in the log), they do not touch your computer
  To control your computer for real, download Wavely for Windows (the button at the top of this box).

On your own Windows computer app_v2.py does NOT use this file: it uses the normal webcam loop.
"""
import os
import threading
import time

import cv2
import mediapipe as mp
import numpy as np
import streamlit as st
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

import commands as gc
import commands_v2 as gc2
import poses

DOWNLOAD_URL = "https://github.com/NebrasJafail/Hand-Gesture-Control/releases/latest"
CODE_URL = "https://github.com/NebrasJafail/Hand-Gesture-Control"

# STUN = a free public helper that lets your browser and the server find each other.
# (If a network blocks the video, a TURN server can be added in Streamlit "Secrets" as ICE_SERVERS.)
RTC_CONFIG = {"iceServers": [{"urls": ["stun:stun.l.google.com:19302", "stun:stun1.l.google.com:19302"]}]}

MODE_ACTIONS = {"MOUSE": "moves the mouse (pinch = click)", "RIGHT CLICK": "right click",
                "SCROLL": "scrolls the page", "VOLUME": "changes the volume"}


def _rtc_config():
    try:
        servers = st.secrets.get("ICE_SERVERS")
        if servers:
            return {"iceServers": list(servers)}
    except Exception:
        pass
    return RTC_CONFIG


def _new_detector():
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=os.path.join(gc.BASE, "hand_landmarker.task")),
        num_hands=2)
    return vision.HandLandmarker.create_from_options(options)


def analyze_frame(img, detector, model, cols, pose_state=None):
    """One picture (BGR, already mirrored) -> drawn picture + what Wavely sees.
    Returns (picture, info) where info = dict(label, conf, hands, pose, mode)."""
    h, w = img.shape[:2]
    small = cv2.resize(img, (480, int(480 * h / w)))
    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
    result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    hands = result.hand_landmarks
    label, conf, pose, mode = None, 0.0, None, None
    for one in hands:                                   # the 21 points, in Wavely colors
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
                     (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)):
            cv2.line(img, (int(one[a].x * w), int(one[a].y * h)), (int(one[b].x * w), int(one[b].y * h)),
                     (233, 156, 133), 2, cv2.LINE_AA)
        for p in one:
            cv2.circle(img, (int(p.x * w), int(p.y * h)), 4, (189, 170, 238), -1, cv2.LINE_AA)
    if hands:
        hand = max(hands, key=poses.hand_size)
        two = poses.two_hand_gesture(hands[0], hands[1]) if len(hands) == 2 else None
        if two is not None:
            label, conf = two, 1.0
        else:
            probs = model.predict_proba(gc2.hand_to_row(hand, cols))[0]
            best = int(np.argmax(probs))
            label, conf = model.classes_[best], float(probs[best])
            label = poses.fix_thumb_label(hand, label)
            if pose_state is not None:
                pose = poses.update_pose(pose_state, hand)
            else:
                pose = poses.pose_name(hand)
            mode = {"POINT": "MOUSE", "HORNS": "RIGHT CLICK", "TWO": "SCROLL", "THREE": "VOLUME"}.get(pose)
            if mode == "MOUSE":                         # a glowing "cursor" on the finger tip
                tip = hand[8]
                c = (int(tip.x * w), int(tip.y * h))
                overlay = img.copy()
                cv2.circle(overlay, c, 26, (233, 156, 133), -1, cv2.LINE_AA)
                cv2.addWeighted(overlay, 0.35, img, 0.65, 0, img)
                cv2.circle(img, c, 9, (255, 255, 255), -1, cv2.LINE_AA)
        if label == "two_open_hands":
            mode = "ZOOM"
    return img, {"label": label, "conf": conf, "hands": hands, "pose": pose, "mode": mode}


def action_text(label):
    try:
        link = gc2.SETTINGS["gestures"][label]
        text = gc2.ACTION_LABELS.get(link["action"], link["action"])
        if link["action"] == "open_app" and link.get("target"):
            text += ": " + link["target"]
        return text
    except Exception:
        return ""


INTRO_CSS = """<style>
.wv-web{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border-radius:16px;margin:4px 0 10px;
  background:rgba(133,156,233,.14);border:1px solid rgba(133,156,233,.40)}
.wv-web .i{font-size:22px;line-height:1}.wv-web b{color:inherit}
[data-testid="stLinkButton"] a{background:linear-gradient(135deg,#EEAABD,#859CE9)!important;border:none!important;
  border-radius:999px!important}
[data-testid="stLinkButton"] a, [data-testid="stLinkButton"] a *{color:#14123A!important;font-weight:700!important}
</style>"""


def intro():
    st.markdown(INTRO_CSS, unsafe_allow_html=True)
    st.markdown('<div class="wv-web"><div class="i">🌐</div><div><b>Web demo.</b> The camera runs in your browser '
                "and Wavely reads your hand live. A website is not allowed to move your mouse or open your folders, "
                "so here the actions are only shown. To control your computer for real, "
                "<b>download Wavely for Windows</b>.</div></div>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    c1.link_button("⬇️ Download Wavely for Windows", DOWNLOAD_URL, use_container_width=True)
    c2.link_button("💻 Code on GitHub", CODE_URL, use_container_width=True)


def run_live(model, cols, frame_box, info_box, status_html, show_status, emoji):
    """The live camera on the website. Updates the same panel and log as the desktop app."""
    try:
        from streamlit_webrtc import WebRtcMode, webrtc_streamer
        import av
    except Exception:
        info_box.warning("The live camera is not available here. Use the photo below.")
        photo_mode(model, cols, frame_box, info_box, status_html, emoji)
        return

    class Processor:
        def __init__(self):
            self.detector = _new_detector()
            self.lock = threading.Lock()
            self.info = None
            self.events = []
            self.pose_state = poses.new_pose_state()
            self.state = {"label": None, "count": 0, "last_time": 0.0}

        def recv(self, frame):
            img = cv2.flip(frame.to_ndarray(format="bgr24"), 1)
            try:
                img, info = analyze_frame(img, self.detector, model, cols, self.pose_state)
                if not info["hands"]:
                    self.pose_state = poses.new_pose_state()
                command = None if info["mode"] in ("MOUSE", "RIGHT CLICK", "SCROLL", "VOLUME") else info["label"]
                fired = gc.update_state(self.state, command, info["conf"], time.time())
                with self.lock:
                    self.info = info
                    if fired:
                        self.events.append(fired)
            except Exception as e:                     # never stop the video because of one bad picture
                with self.lock:
                    self.info = {"label": None, "conf": 0, "hands": [], "pose": None, "mode": None, "error": str(e)}
            return av.VideoFrame.from_ndarray(img, format="bgr24")

    with frame_box.container():
        ctx = webrtc_streamer(
            key="wavely-live",
            mode=WebRtcMode.SENDRECV,
            rtc_configuration=_rtc_config(),
            video_processor_factory=Processor,
            media_stream_constraints={"video": {"width": 640, "height": 480}, "audio": False},
            async_processing=True,
        )
    st.caption("Press **START** and allow the camera. If the video does not start after a few seconds, "
               "your network may block live video: use **Take a photo** below.")
    with st.expander("📸 Camera not starting? Take a photo instead"):
        photo_mode(model, cols, None, None, status_html, emoji)

    last_panel, last_mode = None, None
    while ctx.state.playing:
        p = ctx.video_processor
        if p is not None:
            with p.lock:
                info = p.info
                events, p.events = p.events, []
            for g in events:
                st.session_state.log.append(time.strftime("%H:%M:%S") + "  " + emoji.get(g, "") + " " + g
                                            + ": " + action_text(g) + " (in the desktop app)")
            if info is not None:
                if info["mode"] != last_mode:
                    last_mode = info["mode"]
                    if last_mode in MODE_ACTIONS:
                        st.session_state.log.append(time.strftime("%H:%M:%S") + "  " + last_mode + ": "
                                                    + MODE_ACTIONS[last_mode] + " (in the desktop app)")
                panel = status_html(info["label"], info["conf"], info["hands"], info["mode"], info["pose"])
                if panel != last_panel or events:
                    info_box.markdown(panel, unsafe_allow_html=True)
                    show_status(info["mode"] or "")
                    last_panel = panel
        time.sleep(0.25)


@st.cache_resource
def _photo_detector():
    return _new_detector()


def photo_mode(model, cols, frame_box, info_box, status_html, emoji):
    """Back-up: one photo from the browser camera (works on every network)."""
    shot = st.camera_input("Show one hand and take a photo", key="wv_photo")
    if shot is None:
        return
    img = cv2.imdecode(np.frombuffer(shot.getvalue(), np.uint8), cv2.IMREAD_COLOR)
    img = cv2.flip(img, 1)
    img, info = analyze_frame(img, _photo_detector(), model, cols, None)
    st.image(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), caption="The 21 hand points Wavely found")
    st.markdown(status_html(info["label"], info["conf"], info["hands"], info["mode"], info["pose"]),
                unsafe_allow_html=True)
    if info["mode"] in MODE_ACTIONS:
        st.success("In the desktop app this hand shape " + MODE_ACTIONS[info["mode"]] + ".")
    elif info["label"] and info["conf"] >= 0.8:
        st.success("In the desktop app this gesture runs: " + action_text(info["label"]))
    elif info["hands"]:
        st.info("Wavely is not sure enough (it needs 80%), so the desktop app would do nothing.")
    else:
        st.warning("No hand found. Try again with your hand in the light.")
