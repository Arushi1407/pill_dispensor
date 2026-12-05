import cv2, face_recognition, numpy as np, serial, time, sys
from collections import deque

# ===== SERIAL / MOTOR CONFIG =====
ARDUINO_PORT = "/dev/ttyACM0"
ARDUINO_BAUD = 115200

STEPS_PER_QUAD = 25                 # 1 quadrant = 25 steps (your calibration)
QUADS_MAP = {
    "Arushi": 1,                    # quadrants before extra
    "atharv": 1,
    "harsh":  2,
}
HALF_QUADRANT = 0.1                 # add 0.5 quadrant at the end
# Total quadrants moved = QUADS_MAP[name] + HALF_QUADRANT

# ===== FACE / TIMING =====
DIST_THRESHOLD = 0.5
CONFIRM_FRAMES = 3                  # same name required this many processed frames
CLEAR_SECONDS = 30.0                # re-arm after this long with no known face

# ===== FALLBACK TIMING (if Arduino 'DONE' not seen) =====
ASSUMED_STEPS_PER_SEC = 300.0
MARGIN_SEC = 0.6

# ===== SERIAL HELPERS =====
def open_arduino(port, baud):
    try:
        ser = serial.Serial(port, baud, timeout=0.2)
        time.sleep(1.0)
        ser.reset_input_buffer(); ser.reset_output_buffer()
        print(f"Opened Arduino serial on {port} @ {baud}")
        return ser
    except Exception as e:
        print("Arduino open failed:", e)
        return None

def send_and_wait_done(ser, steps):
    """
    Send one DELTA:<steps> and wait for Arduino 'DONE'.
    Since Arduino runs the DC motor AFTER each move completes,
    sending a single combined move ensures DC runs only once at the very end.
    """
    if not ser:
        # fallback timing (include ~1s for DC spin after motion)
        time.sleep(abs(steps)/ASSUMED_STEPS_PER_SEC + 1.0 + MARGIN_SEC)
        return
    cmd = f"DELTA:{int(steps)}\n"
    ser.write(cmd.encode()); ser.flush()
    print("Sent ->", cmd.strip())
    start = time.time()
    timeout = max(0.2, abs(steps)/ASSUMED_STEPS_PER_SEC + 1.0 + MARGIN_SEC)
    print(f"Waiting up to ~{timeout:.2f}s for DONE...")
    while time.time() - start < timeout:
        try:
            line = ser.readline().decode(errors="ignore").strip()
            if line:
                print("Arduino ->", line)
                if "done" in line.lower():  # Arduino prints DONE after stepper+DC
                    break
        except Exception:
            pass

# ===== LOAD KNOWN FACES =====
arushi_img = face_recognition.load_image_file("arushi.jpeg")
arushi_enc = face_recognition.face_encodings(arushi_img)[0]
atharv_img = face_recognition.load_image_file("atharv.jpg")
atharv_enc = face_recognition.face_encodings(atharv_img)[0]
harsh_img = face_recognition.load_image_file("harsh.jpg")
harsh_enc = face_recognition.face_encodings(harsh_img)[0]

encs = [arushi_enc, atharv_enc, harsh_enc]
names = ["Arushi", "atharv", "harsh"]

# ===== OPEN CAMERA + SERIAL =====
ser = open_arduino(ARDUINO_PORT, ARDUINO_BAUD)
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Cannot open camera"); sys.exit(1)
print("Press 'q' to quit.")

# ===== STATE =====
recent_names = deque(maxlen=CONFIRM_FRAMES)
armed = True
last_seen_time = 0.0

while True:
    ok, frame = cap.read()
    if not ok:
        print("Camera read fail"); break

    small = cv2.resize(frame, (0,0), fx=0.25, fy=0.25)
    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

    # face detection + recognition
    locs = face_recognition.face_locations(rgb)
    encs_frame = face_recognition.face_encodings(rgb, locs)

    best_name = "Unknown"
    best_dist = 1.0
    for fe in encs_frame:
        d = face_recognition.face_distance(encs, fe)
        i = int(np.argmin(d))
        if d[i] < best_dist:
            best_dist = float(d[i])
            best_name = names[i] if d[i] < DIST_THRESHOLD else "Unknown"

    # update confirmation window + last-seen time
    recent_names.append(best_name)
    known_now = (best_name != "Unknown")
    now = time.time()
    if known_now:
        last_seen_time = now

    # re-arm when no known face for a while
    if not armed and (now - last_seen_time) >= CLEAR_SECONDS:
        armed = True
        recent_names.clear()
        print("Re-armed (scene clear).")

    # trigger once per arrival (single combined move so DC runs only once)
    if armed:
        if len(recent_names) == CONFIRM_FRAMES and len(set(recent_names)) == 1 and recent_names[-1] != "Unknown":
            who = recent_names[-1]
            base_quads = QUADS_MAP.get(who, 0)
            total_quads = base_quads + HALF_QUADRANT  # add 0.5 quadrant
            total_steps = int(round(total_quads * STEPS_PER_QUAD))  # round to nearest whole step

            if total_steps != 0:
                print(f"[TRIGGER] {who}: base {base_quads}q + 0.5q = {total_quads}q -> {total_steps} steps")
                send_and_wait_done(ser, total_steps)  # DC will run once after this completes
                armed = False
                recent_names.clear()

    # draw UI
    face_names = [best_name]*len(locs)
    for (top,right,bottom,left), nm in zip(locs, face_names):
        top*=4; right*=4; bottom*=4; left*=4
        cv2.rectangle(frame,(left,top),(right,bottom),(0,255,0),2)
        cv2.rectangle(frame,(left,bottom-35),(right,bottom),(0,255,0),cv2.FILLED)
        cv2.putText(frame,nm,(left+6,bottom-6),cv2.FONT_HERSHEY_DUPLEX,0.8,(255,255,255),1)

    cv2.imshow("Video", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release(); cv2.destroyAllWindows()
if ser: ser.close()

