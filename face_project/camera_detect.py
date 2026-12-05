import cv2
import face_recognition
import numpy as np

# === STEP 1: Load your image and encode your face ===
your_image = face_recognition.load_image_file("arushi.jpeg")  # <-- Replace with your image file
your_face_encoding = face_recognition.face_encodings(your_image)[0]

sreeja_image = face_recognition.load_image_file("sreeja.jpeg")
sreeja_image_encoding = face_recognition.face_encodings(sreeja_image)[0]

sparsh_image = face_recognition.load_image_file("sparsh.jpeg")
sparsh_image_encoding = face_recognition.face_encodings(sparsh_image)[0]

#daksh_image = face_recognition.load_image_file("daksh.png")
#daksh_image_encoding = face_recognition.face_encodings(daksh_image)[0]



known_face_encodings = [your_face_encoding,sreeja_image_encoding,sparsh_image_encoding]
known_face_names = ["Arushi","Sreeja", "Sparsh"]  # <-- Replace with your name

# === STEP 2: Initialize variables ===
face_locations = []
face_encodings = []
face_names = []
process_this_frame = True

# === STEP 3: Open the webcam ===
video_capture = cv2.VideoCapture(0)

print("Press 'q' to quit.")

while True:
    ret, frame = video_capture.read()
    if not ret:
        print("Failed to capture frame from camera. Exiting...")
        break

    # Resize frame for faster processing
    small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)

    # Convert the image from BGR (OpenCV) to RGB (face_recognition)
    rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

    if process_this_frame:
        # Find all face locations and encodings in the current frame
        face_locations = face_recognition.face_locations(rgb_small_frame)
        face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)

        face_names = []
        for face_encoding in face_encodings:
            # Compare face with known faces
            matches = face_recognition.compare_faces(known_face_encodings, face_encoding)
            name = "Unknown"

            # Use the known face with the smallest distance to the new face
            face_distances = face_recognition.face_distance(known_face_encodings, face_encoding)
            best_match_index = np.argmin(face_distances)
            if matches[best_match_index]:
                name = known_face_names[best_match_index]

            face_names.append(name)

    process_this_frame = not process_this_frame

    # Display the results
    for (top, right, bottom, left), name in zip(face_locations, face_names):
        # Scale back up face locations since the frame we detected in was scaled to 1/4 size
        top *= 4
        right *= 4
        bottom *= 4
        left *= 4

        # Draw a box around the face
        cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)

        # Draw a label with a name below the face
        cv2.rectangle(frame, (left, bottom - 35), (right, bottom), (0, 255, 0), cv2.FILLED)
        cv2.putText(frame, name, (left + 6, bottom - 6), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1)

    # Display the resulting image
    cv2.imshow('Video', frame)

    # Hit 'q' on the keyboard to quit!
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Release handle to the webcam
video_capture.release()
cv2.destroyAllWindows()

