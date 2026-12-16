# Smart Attendance System — presentation build

This is a runnable Flask + SQLite academic demonstration build. It includes:
- Admin login
- Student records
- Session creation and closing
- Attendance marking with per-session duplicate prevention
- Attendance history
- CSV and PDF export
- Browser camera preview on the live page

## Run it
Recommended: Python 3.10 or newer.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

Development login: `admin` / `admin123`

## Demo flow
1. Login.
2. Add two or three demo students.
3. Create a session (e.g. "CSE-A Morning Lecture", subject "AI").
4. Open Live Attendance. Select a student and use the demo Mark Attendance action.
5. Try marking the same student again; the database prevents a duplicate in that session.
6. Open Attendance and export CSV/PDF.

## Important academic honesty note
This build is the working web/database demonstration layer. It does **not** yet implement MTCNN, FaceNet, SVM identity matching, or EAR-based anti-spoofing. The submitted synopsis specifies those as the computer-vision pipeline. Do not claim these modules are operational in this build. Present them as the planned/next integration stage unless you have implemented and tested them separately. A browser camera preview alone is not face recognition or liveness detection.

For a final integrated version, add a separate Python vision module using MTCNN face detection, a verified FaceNet 128-D embedding model, cosine/SVM matching, and blink/micro-motion PAD; validate the thresholds on consenting test participants. Biometric data is sensitive: obtain consent and restrict access.
