# gui.py
# Ultimate JARVIS HUD with Advanced Vision System
# Requires: PySide6, psutil, opencv-python, numpy
# deepface (for emotion analysis)
# Run: pip install PySide6 psutil opencv-python numpy

import sys, math, random, time, json
from datetime import datetime
from threading import Thread, Lock
from queue import Queue
from pathlib import Path
from collections import deque
import pickle

try:
    import psutil
except Exception:
    psutil = None

import cv2
import numpy as np

try:
    from deepface import DeepFace
    DEEPFACE_AVAILABLE = True
except:
    DEEPFACE_AVAILABLE = False

try:
    from cryptography.fernet import Fernet
    ENCRYPTION_AVAILABLE = True
except:
    ENCRYPTION_AVAILABLE = False

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, Signal, QObject
from PySide6.QtGui import (QPainter, QColor, QPen, QFont, QLinearGradient,
                           QRadialGradient, QPainterPath, QImage, QPixmap,
                           QConicalGradient)
from PySide6.QtWidgets import (QApplication, QWidget, QMainWindow, QLabel, QVBoxLayout,
                               QHBoxLayout, QFrame, QSizePolicy, QGridLayout, QPushButton,
                               QLineEdit, QMessageBox, QScrollArea, QTextEdit, QInputDialog)

# ---------- Configuration ----------
class VisionConfig:
    """Vision system configuration"""
    RESOLUTION = (640, 480)
    TARGET_FPS = 30
    CAMERA_INDEX = 0
    FACE_CONFIDENCE_THRESHOLD = 0.7
    OBJECT_CONFIDENCE_THRESHOLD = 0.6
    MOTION_THRESHOLD = 0.005
    RECOGNITION_THRESHOLD = 80
    ENABLE_FACE_RECOGNITION = True
    ENABLE_OBJECT_DETECTION = True
    ENABLE_EMOTION_ANALYSIS = DEEPFACE_AVAILABLE
    SNAPSHOT_DIR = Path("data/output/snapshots")
    FACE_DB_PATH = Path("data/output/faces.enc")
    USE_ENCRYPTION = ENCRYPTION_AVAILABLE

# ---------- Helpers ----------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def smoothstep(edge0, edge1, x):
    t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3 - 2 * t)

def lerp(a, b, t):
    return a + (b - a) * t

# ---------- Particle System ----------
class Particle:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.vx = random.uniform(-1, 1)
        self.vy = random.uniform(-2, 0)
        self.life = 1.0
        self.max_life = random.uniform(0.5, 1.5)
        self.size = random.uniform(1, 3)
        self.color_shift = random.uniform(0, 360)

    def update(self, dt):
        self.x += self.vx * dt * 50
        self.y += self.vy * dt * 50
        self.vy += dt * 100
        self.life -= dt / self.max_life
        return self.life > 0

# ---------- Advanced Vision System ----------
class AdvancedVisionSystem(QObject):
    """Advanced vision system with face recognition, object detection, and analytics"""
    
    analysis_updated = Signal(dict)
    
    def __init__(self):
        super().__init__()
        self.config = VisionConfig()
        self.running = False
        self.capture = None
        self.capture_thread = None
        
        # Queues and locks
        self.frame_queue = Queue(maxsize=2)
        self.analysis_queue = Queue(maxsize=1)
        self.emotion_queue = Queue(maxsize=1)
        self.db_lock = Lock()
        
        # Models
        self.face_cascade = None
        self.eye_cascade = None
        self.smile_cascade = None
        self.face_recognizer = None
        self.yolo_net = None
        self.yolo_class_names = []
        
        # Face database
        self.known_faces = {}
        self.encryption_key = None
        
        # Analytics
        self.prev_frame_gray = None
        self.metrics = {
            'frames_captured': 0,
            'frames_processed': 0,
            'faces_detected': 0,
            'objects_detected': 0,
            'avg_process_time': 0.0,
            'current_fps': 0.0,
            'motion_events': 0
        }
        self.processing_times = deque(maxlen=30)
        self.last_metric_time = time.monotonic()
        
        # Current state
        self.current_emotion = "Analyzing"
        self.current_detections = []
        
        # Initialize
        self._ensure_directories()
        self._initialize_encryption()
        self._initialize_models()
        self._load_face_db()
        
    def _ensure_directories(self):
        """Create necessary directories"""
        self.config.SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        self.config.FACE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        
    def _initialize_encryption(self):
        """Initialize encryption for face database"""
        if not self.config.USE_ENCRYPTION or not ENCRYPTION_AVAILABLE:
            return
            
        key_file = Path("data/.vision_key")
        key_file.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            if key_file.exists():
                self.encryption_key = key_file.read_bytes()
            else:
                self.encryption_key = Fernet.generate_key()
                key_file.write_bytes(self.encryption_key)
                key_file.chmod(0o600)
        except Exception as e:
            print(f"Encryption setup failed: {e}")
            self.config.USE_ENCRYPTION = False
            
    def _initialize_models(self):
        """Load OpenCV models"""
        try:
            # Haar Cascades
            haar_path = cv2.data.haarcascades
            self.face_cascade = cv2.CascadeClassifier(
                str(Path(haar_path) / 'haarcascade_frontalface_default.xml')
            )
            self.eye_cascade = cv2.CascadeClassifier(
                str(Path(haar_path) / 'haarcascade_eye.xml')
            )
            self.smile_cascade = cv2.CascadeClassifier(
                str(Path(haar_path) / 'haarcascade_smile.xml')
            )
            
            # Face Recognizer
            if self.config.ENABLE_FACE_RECOGNITION and hasattr(cv2, 'face'):
                self.face_recognizer = cv2.face.LBPHFaceRecognizer_create()
                
            # YOLO (if enabled and models available)
            if self.config.ENABLE_OBJECT_DETECTION:
                self._load_yolo()
                
            print("✅ Vision models loaded successfully")
        except Exception as e:
            print(f"Model loading error: {e}")
            
    def _load_yolo(self):
        """Load YOLO object detection model"""
        try:
            model_dir = Path("services/models")
            weights = model_dir / "yolov4-tiny.weights"
            cfg = model_dir / "yolov4-tiny.cfg"
            names = model_dir / "coco.names"
            
            if weights.exists() and cfg.exists():
                self.yolo_net = cv2.dnn.readNet(str(weights), str(cfg))
                if names.exists():
                    self.yolo_class_names = names.read_text().strip().split('\n')
                print("✅ YOLO loaded")
            else:
                print("⚠️ YOLO models not found, object detection disabled")
                self.config.ENABLE_OBJECT_DETECTION = False
        except Exception as e:
            print(f"YOLO loading failed: {e}")
            self.config.ENABLE_OBJECT_DETECTION = False
            
    def start(self) -> bool:
        """Start the vision system"""
        if self.running:
            return True
            
        try:
            # Try multiple backends
            backends = [cv2.CAP_ANY, cv2.CAP_DSHOW, cv2.CAP_MSMF]
            for backend in backends:
                self.capture = cv2.VideoCapture(self.config.CAMERA_INDEX, backend)
                if self.capture and self.capture.isOpened():
                    break
                if self.capture:
                    self.capture.release()
                    self.capture = None
                    
            if not self.capture or not self.capture.isOpened():
                raise IOError("Could not open camera")
                
            # Configure camera
            self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.RESOLUTION[0])
            self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.RESOLUTION[1])
            self.capture.set(cv2.CAP_PROP_FPS, self.config.TARGET_FPS)
            
            self.running = True
            self.capture_thread = Thread(target=self._capture_loop, daemon=True, name="VisionCapture")
            self.capture_thread.start()
            
            print(f"📸 Vision system started: {self.config.RESOLUTION[0]}x{self.config.RESOLUTION[1]}")
            return True
            
        except Exception as e:
            print(f"Failed to start vision: {e}")
            if self.capture:
                self.capture.release()
                self.capture = None
            return False
            
    def _capture_loop(self):
        """Main capture and processing loop"""
        target_interval = 1.0 / self.config.TARGET_FPS
        frame_count = 0
        
        while self.running:
            loop_start = time.monotonic()
            
            try:
                ret, frame = self.capture.read()
                if not ret or frame is None:
                    time.sleep(0.1)
                    continue
                    
                self.metrics['frames_captured'] += 1
                frame_count += 1
                
                # Add frame to queue (non-blocking)
                try:
                    self.frame_queue.put_nowait(frame.copy())
                except:
                    pass
                    
                # Analyze frame periodically
                if frame_count % 5 == 0:
                    if self.analysis_queue.empty():
                        Thread(target=self._analyze_frame, args=(frame.copy(),), daemon=True).start()
                        
                # Update FPS
                now = time.monotonic()
                if now - self.last_metric_time >= 1.0:
                    interval = now - self.last_metric_time
                    self.metrics['current_fps'] = self.metrics['frames_captured'] / interval
                    self.metrics['frames_captured'] = 0
                    self.last_metric_time = now
                    
            except Exception as e:
                print(f"Capture error: {e}")
                time.sleep(0.1)
                
            # FPS control
            elapsed = time.monotonic() - loop_start
            sleep_time = max(0, target_interval - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)
                
    def _analyze_frame(self, frame):
        """Analyze frame for faces, objects, motion"""
        try:
            start_time = time.monotonic()
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            analysis = {
                'timestamp': datetime.now().isoformat(),
                'faces': [],
                'objects': [],
                'motion_detected': False,
                'brightness': float(np.mean(gray)),
                'contrast': float(np.std(gray))
            }
            
            # Motion detection
            analysis['motion_detected'] = self._detect_motion(gray)
            if analysis['motion_detected']:
                self.metrics['motion_events'] += 1
                
            # Face detection
            if self.face_cascade:
                faces = self._detect_faces(frame, gray)
                analysis['faces'] = faces
                self.metrics['faces_detected'] = len(faces)
                
                # Emotion analysis (for first face only, periodically)
                if faces and self.config.ENABLE_EMOTION_ANALYSIS:
                    if self.emotion_queue.empty():
                        x, y, w, h = faces[0]['bbox']
                        face_roi = frame[y:y+h, x:x+w]
                        Thread(target=self._analyze_emotion, args=(face_roi,), daemon=True).start()
                        
            # Object detection (if enabled)
            if self.config.ENABLE_OBJECT_DETECTION and self.yolo_net:
                objects = self._detect_objects(frame)
                analysis['objects'] = objects
                self.metrics['objects_detected'] = len(objects)
                
            # Update metrics
            process_time = time.monotonic() - start_time
            self.processing_times.append(process_time)
            self.metrics['frames_processed'] += 1
            if self.processing_times:
                self.metrics['avg_process_time'] = sum(self.processing_times) / len(self.processing_times)
                
            # Queue analysis result
            try:
                self.analysis_queue.put_nowait(analysis)
                self.analysis_updated.emit(analysis)
            except:
                pass
                
        except Exception as e:
            print(f"Analysis error: {e}")
            
    def _detect_motion(self, gray):
        """Detect motion between frames"""
        motion = False
        if self.prev_frame_gray is not None and self.prev_frame_gray.shape == gray.shape:
            try:
                diff = cv2.absdiff(self.prev_frame_gray, gray)
                _, thresh = cv2.threshold(diff, 30, 255, cv2.THRESH_BINARY)
                motion_pixels = cv2.countNonZero(thresh)
                threshold = gray.shape[0] * gray.shape[1] * self.config.MOTION_THRESHOLD
                motion = motion_pixels > threshold
            except:
                pass
        self.prev_frame_gray = gray.copy()
        return motion
        
    def _detect_faces(self, frame_color, frame_gray):
        """Detect and recognize faces"""
        results = []
        min_neighbors = max(1, int(5 * (1 + (1 - self.config.FACE_CONFIDENCE_THRESHOLD))))
        
        try:
            faces = self.face_cascade.detectMultiScale(
                frame_gray, 1.1, min_neighbors, minSize=(40, 40)
            )
            
            for (x, y, w, h) in faces:
                if w <= 0 or h <= 0:
                    continue
                    
                face_roi_gray = frame_gray[y:y+h, x:x+w]
                
                # Face recognition
                identity = "Unknown"
                confidence = 0.0
                if self.face_recognizer and self.known_faces:
                    try:
                        face_resized = cv2.resize(face_roi_gray, (100, 100))
                        label_id, recog_confidence = self.face_recognizer.predict(face_resized)
                        
                        if recog_confidence < self.config.RECOGNITION_THRESHOLD:
                            names = list(self.known_faces.keys())
                            if 0 <= label_id < len(names):
                                identity = names[label_id]
                                confidence = 1.0 - (recog_confidence / (self.config.RECOGNITION_THRESHOLD * 2))
                    except:
                        pass
                        
                # Detect features
                eyes = 0
                smiling = False
                try:
                    if self.eye_cascade:
                        detected_eyes = self.eye_cascade.detectMultiScale(face_roi_gray, 1.1, 3, minSize=(15, 15))
                        eyes = len(detected_eyes)
                    if self.smile_cascade:
                        smiles = self.smile_cascade.detectMultiScale(face_roi_gray, 1.8, 20, minSize=(25, 25))
                        smiling = len(smiles) > 0
                except:
                    pass
                    
                results.append({
                    'bbox': (int(x), int(y), int(w), int(h)),
                    'identity': identity,
                    'confidence': float(confidence),
                    'eyes': eyes,
                    'smiling': smiling
                })
                
        except Exception as e:
            print(f"Face detection error: {e}")
            
        return results
        
    def _detect_objects(self, frame):
        """Detect objects using YOLO"""
        results = []
        if not self.yolo_net:
            return results
            
        try:
            height, width = frame.shape[:2]
            blob = cv2.dnn.blobFromImage(frame, 1/255.0, (416, 416), swapRB=True, crop=False)
            self.yolo_net.setInput(blob)
            
            layer_names = self.yolo_net.getLayerNames()
            out_layer_indices = self.yolo_net.getUnconnectedOutLayers().flatten()
            output_layers = [layer_names[i - 1] for i in out_layer_indices]
            outputs = self.yolo_net.forward(output_layers)
            
            boxes, confidences, class_ids = [], [], []
            
            for output in outputs:
                for detection in output:
                    scores = detection[5:]
                    class_id = np.argmax(scores)
                    confidence = scores[class_id]
                    
                    if confidence > self.config.OBJECT_CONFIDENCE_THRESHOLD:
                        cx, cy = int(detection[0] * width), int(detection[1] * height)
                        w, h = int(detection[2] * width), int(detection[3] * height)
                        x, y = int(cx - w/2), int(cy - h/2)
                        
                        boxes.append([x, y, w, h])
                        confidences.append(float(confidence))
                        class_ids.append(int(class_id))
                        
            # NMS
            indices = cv2.dnn.NMSBoxes(boxes, confidences, 
                                      self.config.OBJECT_CONFIDENCE_THRESHOLD, 0.4)
            
            if len(indices) > 0:
                if isinstance(indices[0], (list, tuple, np.ndarray)):
                    indices = [i[0] for i in indices]
                    
                for i in indices:
                    x, y, w, h = boxes[i]
                    label = (self.yolo_class_names[class_ids[i]] 
                            if 0 <= class_ids[i] < len(self.yolo_class_names) 
                            else f'id_{class_ids[i]}')
                    
                    results.append({
                        'bbox': (int(x), int(y), int(w), int(h)),
                        'label': label,
                        'confidence': confidences[i]
                    })
                    
        except Exception as e:
            print(f"Object detection error: {e}")
            
        return results
        
    def _analyze_emotion(self, face_roi):
        """Analyze emotion using DeepFace"""
        if not DEEPFACE_AVAILABLE:
            return
            
        try:
            rgb_roi = cv2.cvtColor(face_roi, cv2.COLOR_BGR2RGB)
            analysis = DeepFace.analyze(rgb_roi, actions=['emotion'], enforce_detection=False)
            emotion = analysis[0]['dominant_emotion'].capitalize()
            
            if not self.emotion_queue.full():
                self.emotion_queue.put(emotion)
        except:
            pass
            
    def enroll_face(self, name: str, frame: np.ndarray) -> bool:
        """Enroll a new face in the database"""
        if not name or not self.face_cascade or not self.face_recognizer:
            return False
            
        name = name.strip()
        if not name or name == "Unknown":
            return False
            
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.2, 5, minSize=(80, 80))
            
            if len(faces) != 1:
                return False
                
            x, y, w, h = faces[0]
            face_roi = gray[y:y+h, x:x+w]
            face_encoding = cv2.resize(face_roi, (100, 100))
            
            with self.db_lock:
                self.known_faces[name] = face_encoding
                if self._retrain_recognizer():
                    self._save_face_db()
                    return True
                else:
                    del self.known_faces[name]
                    return False
                    
        except Exception as e:
            print(f"Enrollment error: {e}")
            return False
            
    def _retrain_recognizer(self) -> bool:
        """Retrain face recognizer with current database"""
        if not self.face_recognizer or not self.known_faces:
            return True
            
        try:
            faces = []
            labels = []
            unique_names = sorted(list(self.known_faces.keys()))
            name_map = {name: i for i, name in enumerate(unique_names)}
            
            for name, encoding in self.known_faces.items():
                if name in name_map:
                    faces.append(encoding)
                    labels.append(name_map[name])
                    
            if faces and labels:
                self.face_recognizer.train(faces, np.array(labels))
                return True
            return True
            
        except Exception as e:
            print(f"Retraining error: {e}")
            return False
            
    def _save_face_db(self):
        """Save face database to disk"""
        try:
            data = pickle.dumps(self.known_faces)
            
            if self.config.USE_ENCRYPTION and self.encryption_key:
                cipher = Fernet(self.encryption_key)
                data = cipher.encrypt(data)
                
            self.config.FACE_DB_PATH.write_bytes(data)
            print(f"✅ Face DB saved ({len(self.known_faces)} faces)")
        except Exception as e:
            print(f"Failed to save face DB: {e}")
            
    def _load_face_db(self):
        """Load face database from disk"""
        if not self.config.FACE_DB_PATH.exists():
            return
            
        try:
            data = self.config.FACE_DB_PATH.read_bytes()
            
            if self.config.USE_ENCRYPTION and self.encryption_key:
                try:
                    cipher = Fernet(self.encryption_key)
                    data = cipher.decrypt(data)
                except:
                    pass  # Try unencrypted
                    
            self.known_faces = pickle.loads(data)
            
            if self.known_faces:
                self._retrain_recognizer()
                
            print(f"✅ Loaded {len(self.known_faces)} faces")
        except Exception as e:
            print(f"Failed to load face DB: {e}")
            
    def get_frame(self, timeout=0.05):
        """Get latest frame"""
        try:
            return self.frame_queue.get(timeout=timeout)
        except:
            return None
            
    def get_analysis(self):
        """Get latest analysis"""
        try:
            return self.analysis_queue.get_nowait()
        except:
            return None
            
    def get_emotion(self):
        """Get latest emotion"""
        try:
            return self.emotion_queue.get_nowait()
        except:
            return None
            
    def capture_snapshot(self, filename=None):
        """Save current frame as snapshot"""
        frame = self.get_frame(timeout=0.2)
        if frame is None:
            return None
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = filename or f"snapshot_{timestamp}.jpg"
        output_path = self.config.SNAPSHOT_DIR / filename
        
        try:
            cv2.imwrite(str(output_path), frame)
            return str(output_path)
        except Exception as e:
            print(f"Snapshot error: {e}")
            return None
            
    def stop(self):
        """Stop vision system"""
        self.running = False
        if self.capture_thread:
            self.capture_thread.join(timeout=2.0)
        if self.capture:
            self.capture.release()
            self.capture = None
        print("✅ Vision system stopped")
        
    def get_stats(self):
        """Get system statistics"""
        return self.metrics.copy()

# ---------- Enhanced Camera Widget ----------
class CompactCameraWidget(QFrame):
    """Compact camera widget for bottom-left position"""
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(10,15,25,240), stop:1 rgba(20,30,45,240));
                border-radius:12px; 
                border:2px solid rgba(0,200,255,80); 
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        
        # Title bar with controls
        title_bar = QHBoxLayout()
        self.title = QLabel("🎥 AI VISION")
        self.title.setStyleSheet("color:#00E5FF; font-weight:800; font-size:11px;")
        title_bar.addWidget(self.title)
        title_bar.addStretch()
        
        self.snapshot_btn = QPushButton("📸")
        self.snapshot_btn.setStyleSheet("""
            QPushButton { 
                background: rgba(0,200,255,100); 
                border-radius: 3px; 
                padding: 2px 6px;
                color: white;
                font-weight: bold;
                font-size: 10px;
            }
            QPushButton:hover { background: rgba(0,220,255,150); }
        """)
        self.snapshot_btn.clicked.connect(self.take_snapshot)
        title_bar.addWidget(self.snapshot_btn)
        
        self.enroll_btn = QPushButton("➕")
        self.enroll_btn.setStyleSheet(self.snapshot_btn.styleSheet())
        self.enroll_btn.clicked.connect(self.enroll_face)
        title_bar.addWidget(self.enroll_btn)
        
        layout.addLayout(title_bar)
        
        # Video display
        self.video_label = QLabel("Initializing...")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("""
            border: 2px solid rgba(0,255,255,100); 
            border-radius: 8px;
            background: rgba(0,0,0,150);
            color: #00FFD0;
            font-size: 10px;
        """)
        self.video_label.setMinimumHeight(180)
        self.video_label.setMaximumHeight(220)
        layout.addWidget(self.video_label, 1)
        
        # Status panel
        self.status_label = QLabel("Status: Initializing...")
        self.status_label.setStyleSheet("color: #00FFD0; font-size: 9px; font-family: 'Consolas';")
        layout.addWidget(self.status_label)
        
        # Initialize vision system
        self.vision_system = AdvancedVisionSystem()
        self.vision_system.analysis_updated.connect(self.on_analysis_updated)
        
        self.current_analysis = None
        self.current_frame = None
        
        # Start vision system
        if self.vision_system.start():
            self.video_label.setText("✅ Vision Active")
        else:
            self.video_label.setText("❌ Camera N/A")
            
        # Update timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_display)
        self.timer.start(33)  # ~30 FPS

    def on_analysis_updated(self, analysis: dict):
        """Handle analysis updates"""
        self.current_analysis = analysis
        
    def update_display(self):
        """Update video display"""
        # Get frame
        frame = self.vision_system.get_frame(timeout=0.01)
        if frame is not None:
            self.current_frame = frame.copy()
            
        # Check for emotion update
        emotion = self.vision_system.get_emotion()
        if emotion:
            self.vision_system.current_emotion = emotion
            
        # Draw frame with overlays
        if self.current_frame is not None:
            display_frame = self.current_frame.copy()
            
            if self.current_analysis:
                self._draw_overlays(display_frame, self.current_analysis)
                
            # Resize for compact display
            display_frame = cv2.resize(display_frame, (480, 270))
            
            # Convert to Qt image
            h, w, ch = display_frame.shape
            bytes_per_line = ch * w
            qt_image = QImage(display_frame.data, w, h, bytes_per_line, QImage.Format_BGR888)
            self.video_label.setPixmap(QPixmap.fromImage(qt_image))
            
        # Update status
        self._update_status()
        
    def _draw_overlays(self, frame, analysis):
        """Draw detection overlays on frame"""
        # Draw faces
        for face in analysis.get('faces', []):
            x, y, w, h = face['bbox']
            identity = face['identity']
            confidence = face['confidence']
            
            # Color based on recognition
            if identity != "Unknown":
                color = (0, 255, 0)  # Green for known
            else:
                color = (0, 255, 255)  # Cyan for unknown
                
            # Draw futuristic box
            self._draw_futuristic_box(frame, x, y, w, h, color)
            
            # Draw label
            label = identity
            if confidence > 0:
                label += f" {confidence:.0%}"
            if face.get('smiling'):
                label += " 😊"
                
            cv2.putText(frame, label, (x, y - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            # Draw emotion
            if self.vision_system.current_emotion != "Analyzing":
                cv2.putText(frame, self.vision_system.current_emotion,
                           (x, y + h + 15),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 200, 0), 2)
                           
        # Draw objects
        for obj in analysis.get('objects', []):
            x, y, w, h = obj['bbox']
            label = obj['label']
            confidence = obj['confidence']
            
            color = (255, 100, 200)
            cv2.rectangle(frame, (int(x), int(y)), (int(x+w), int(y+h)), color, 2)
            cv2.putText(frame, f"{label} {confidence:.0%}",
                       (int(x), int(y) - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
                       
        # Draw motion indicator
        if analysis.get('motion_detected'):
            cv2.putText(frame, "⚡ MOTION", (10, 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                       
    def _draw_futuristic_box(self, frame, x, y, w, h, color):
        """Draw futuristic corner-style bounding box"""
        corner_len = 15
        thickness = 2
        
        # Top-left
        cv2.line(frame, (x, y), (x + corner_len, y), color, thickness)
        cv2.line(frame, (x, y), (x, y + corner_len), color, thickness)
        
        # Top-right
        cv2.line(frame, (x + w, y), (x + w - corner_len, y), color, thickness)
        cv2.line(frame, (x + w, y), (x + w, y + corner_len), color, thickness)
        
        # Bottom-left
        cv2.line(frame, (x, y + h), (x + corner_len, y + h), color, thickness)
        cv2.line(frame, (x, y + h), (x, y + h - corner_len), color, thickness)
        
        # Bottom-right
        cv2.line(frame, (x + w, y + h), (x + w - corner_len, y + h), color, thickness)
        cv2.line(frame, (x + w, y + h), (x + w, y + h - corner_len), color, thickness)
        
    def _update_status(self):
        """Update status text"""
        stats = self.vision_system.get_stats()
        
        status_parts = []
        status_parts.append(f"FPS: {stats['current_fps']:.1f}")
        status_parts.append(f"Faces: {stats['faces_detected']}")
        
        if stats['objects_detected'] > 0:
            status_parts.append(f"Obj: {stats['objects_detected']}")
            
        status_parts.append(f"Known: {len(self.vision_system.known_faces)}")
        
        self.status_label.setText(" | ".join(status_parts))
        
    def take_snapshot(self):
        """Take a snapshot"""
        path = self.vision_system.capture_snapshot()
        if path:
            QMessageBox.information(self, "Snapshot", f"Saved: {path}")
        else:
            QMessageBox.warning(self, "Snapshot", "Failed to capture snapshot")
            
    def enroll_face(self):
        """Enroll a new face"""
        if self.current_frame is None:
            QMessageBox.warning(self, "Enrollment", "No frame available")
            return
            
        name, ok = QInputDialog.getText(self, "Enroll Face", "Enter name:")
        if ok and name:
            if self.vision_system.enroll_face(name, self.current_frame):
                QMessageBox.information(self, "Success", f"Face '{name}' enrolled!")
            else:
                QMessageBox.warning(self, "Failed", 
                    "Enrollment failed. Ensure exactly one face is visible.")
                    
    def stop_camera(self):
        """Stop camera"""
        if hasattr(self, 'timer'):
            self.timer.stop()
        if hasattr(self, 'vision_system'):
            self.vision_system.stop()

# ---------- Widgets ----------
class SectionTitle(QLabel):
    def __init__(self, text):
        super().__init__(text)
        self.setStyleSheet("color:#00E5FF; font-weight:800; font-size:13px; letter-spacing:2px;")

class NeonBar(QWidget):
    def __init__(self, title, init=0.0, style='rainbow', unit='%'):
        super().__init__()
        self.title = title
        self.value = float(init)
        self.target_value = float(init)
        self.animated_value = float(init)
        self.pulse_phase = 0
        self.unit = unit
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.style = style
        
    def setValue(self, v):
        self.target_value = clamp(float(v), 0.0, 100.0)
        
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(8, 8, -8, -8)
        
        # Smooth animation
        self.animated_value = lerp(self.animated_value, self.target_value, 0.15)
        
        # Background
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(14, 18, 24, 230))
        p.drawRoundedRect(self.rect(), 12, 12)
        
        # Animated border
        border_grad = QLinearGradient(0, 0, self.width(), 0)
        t = (math.sin(self.pulse_phase) + 1) / 2
        border_grad.setColorAt(0, QColor(0, 200, 255, int(100 + 100 * t)))
        border_grad.setColorAt(0.5, QColor(255, 0, 200, int(100 + 100 * t)))
        border_grad.setColorAt(1, QColor(0, 200, 255, int(100 + 100 * t)))
        p.setPen(QPen(border_grad, 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(self.rect(), 12, 12)
        
        # Title
        p.setPen(QColor(200, 240, 255))
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        p.drawText(r.x(), r.y() - 2, r.width(), 16, Qt.AlignLeft | Qt.AlignTop, self.title.upper())
        
        # Bar background
        bar = QRectF(r.x(), r.y() + 22, r.width(), 16)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 26, 38, 220))
        p.drawRoundedRect(bar, 8, 8)
        
        # Bar fill
        w = bar.width() * (self.animated_value / 100.0)
        fill = QRectF(bar.x(), bar.y(), w, bar.height())
        grad = QLinearGradient(fill.topLeft(), fill.topRight())
        
        if self.style == 'rainbow':
            grad.setColorAt(0.0, QColor(0, 200, 255))
            grad.setColorAt(0.5, QColor(100, 255, 200))
            grad.setColorAt(1.0, QColor(255, 100, 200))
        elif self.style == 'pink':
            grad.setColorAt(0.0, QColor(255, 100, 220))
            grad.setColorAt(1.0, QColor(200, 50, 255))
        elif self.style == 'green':
            grad.setColorAt(0.0, QColor(40, 220, 120))
            grad.setColorAt(1.0, QColor(20, 160, 100))
        elif self.style == 'fire':
            grad.setColorAt(0.0, QColor(255, 150, 0))
            grad.setColorAt(0.5, QColor(255, 100, 50))
            grad.setColorAt(1.0, QColor(255, 50, 0))
        else:
            grad.setColorAt(0.0, QColor(80, 200, 255))
            grad.setColorAt(1.0, QColor(150, 120, 255))
        
        p.setBrush(grad)
        p.drawRoundedRect(fill, 8, 8)
        
        # Shine effect
        if w > 20:
            shine_x = fill.x() + (w * ((math.sin(self.pulse_phase * 2) + 1) / 2))
            shine_grad = QLinearGradient(shine_x - 15, 0, shine_x + 15, 0)
            shine_grad.setColorAt(0, QColor(255, 255, 255, 0))
            shine_grad.setColorAt(0.5, QColor(255, 255, 255, 80))
            shine_grad.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(fill, shine_grad)
        
        # Value text
        p.setPen(QColor(240, 250, 255))
        p.setFont(QFont("Consolas", 12, QFont.Bold))
        txt = f"{int(self.animated_value)}{self.unit}"
        p.drawText(r, Qt.AlignRight | Qt.AlignVCenter, txt)

class StatCard(QFrame):
    def __init__(self, title, bars):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(15,20,30,240), stop:1 rgba(10,15,25,240));
                border-radius:15px; 
                border:2px solid rgba(0,200,255,60); 
            }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)
        lay.addWidget(SectionTitle(title))
        for b in bars:
            lay.addWidget(b)

class NetworkStats(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(10,15,25,240), stop:1 rgba(20,30,45,240));
                border-radius:15px; 
                border:2px solid rgba(0,200,255,60); 
            }
            QLabel { color:#DCECFB; font-size:11px; font-family:'Consolas'; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        lay.addWidget(SectionTitle("🌐 NETWORK STATUS"))
        self.ip = QLabel("IP: Scanning...")
        self.up = QLabel("Upload: 0.0 MB/s")
        self.down = QLabel("Download: 0.0 MB/s")
        self.packets = QLabel("Packets: 0")
        lay.addWidget(self.ip)
        lay.addWidget(self.up)
        lay.addWidget(self.down)
        lay.addWidget(self.packets)
        lay.addStretch()

class ClockCard(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(10,15,25,240), stop:1 rgba(20,30,45,240));
                border-radius:15px; 
                border:2px solid rgba(0,200,255,60); 
            }
            QLabel { color:#EAF6FF; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        self.timeLbl = QLabel("--:--:--")
        self.timeLbl.setStyleSheet("font-size:32px; font-weight:900; color:#00E5FF;")
        self.dateLbl = QLabel("")
        self.dateLbl.setStyleSheet("color:#AFC7DA; font-size:11px;")
        self.uptimeLbl = QLabel("Uptime: 00:00:00")
        self.uptimeLbl.setStyleSheet("color:#00FFD0; font-size:10px;")
        lay.addWidget(self.timeLbl)
        lay.addWidget(self.dateLbl)
        lay.addWidget(self.uptimeLbl)

    def tick(self, uptime_seconds):
        now = datetime.now()
        self.timeLbl.setText(now.strftime("%H:%M:%S"))
        self.dateLbl.setText(now.strftime("%A, %d %b %Y"))
        
        hours = int(uptime_seconds // 3600)
        minutes = int((uptime_seconds % 3600) // 60)
        seconds = int(uptime_seconds % 60)
        self.uptimeLbl.setText(f"Uptime: {hours:02d}:{minutes:02d}:{seconds:02d}")

class VisionStatsCard(QFrame):
    """Vision system statistics card"""
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(10,15,25,240), stop:1 rgba(20,30,45,240));
                border-radius:15px; 
                border:2px solid rgba(0,200,255,60); 
            }
            QLabel { color:#DCECFB; font-size:11px; font-family:'Consolas'; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        lay.addWidget(SectionTitle("👁️ VISION ANALYTICS"))
        
        self.faces_total = QLabel("Faces: 0")
        self.objects_total = QLabel("Objects: 0")
        self.motion_events = QLabel("Motion: 0")
        self.avg_process = QLabel("Process: 0ms")
        self.known_faces = QLabel("Known: 0")
        
        lay.addWidget(self.faces_total)
        lay.addWidget(self.objects_total)
        lay.addWidget(self.motion_events)
        lay.addWidget(self.avg_process)
        lay.addWidget(self.known_faces)
        lay.addStretch()
        
    def update_stats(self, stats):
        """Update with vision stats"""
        self.faces_total.setText(f"Faces: {stats.get('faces_detected', 0)}")
        self.objects_total.setText(f"Objects: {stats.get('objects_detected', 0)}")
        self.motion_events.setText(f"Motion: {stats.get('motion_events', 0)}")
        avg_ms = stats.get('avg_process_time', 0) * 1000
        self.avg_process.setText(f"Process: {avg_ms:.1f}ms")
        self.known_faces.setText(f"Known: {stats.get('known_faces', 0)}")

class SystemInfoCard(QFrame):
    """System information card"""
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(10,15,25,240), stop:1 rgba(20,30,45,240));
                border-radius:15px; 
                border:2px solid rgba(0,200,255,60); 
            }
            QLabel { color:#DCECFB; font-size:10px; font-family:'Consolas'; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(6)
        lay.addWidget(SectionTitle("⚙️ SYSTEM INFO"))
        
        self.os_info = QLabel("OS: Unknown")
        self.cpu_cores = QLabel("CPU Cores: 0")
        self.total_mem = QLabel("Total RAM: 0 GB")
        self.total_disk = QLabel("Total Disk: 0 GB")
        self.boot_time = QLabel("Boot Time: --")
        
        lay.addWidget(self.os_info)
        lay.addWidget(self.cpu_cores)
        lay.addWidget(self.total_mem)
        lay.addWidget(self.total_disk)
        lay.addWidget(self.boot_time)
        lay.addStretch()
        
        self.load_system_info()
        
    def load_system_info(self):
        """Load static system information"""
        if not psutil:
            return
            
        try:
            import platform
            self.os_info.setText(f"OS: {platform.system()} {platform.release()}")
            self.cpu_cores.setText(f"CPU Cores: {psutil.cpu_count()}")
            
            mem = psutil.virtual_memory()
            self.total_mem.setText(f"Total RAM: {mem.total / (1024**3):.1f} GB")
            
            disk = psutil.disk_usage('/')
            self.total_disk.setText(f"Total Disk: {disk.total / (1024**3):.1f} GB")
            
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            self.boot_time.setText(f"Boot: {boot_time.strftime('%Y-%m-%d %H:%M')}")
        except:
            pass

class QuantumCore(QWidget):
    """Enhanced quantum core with JARVIS text"""
    def __init__(self):
        super().__init__()
        self.phase = 0.0
        self.particles = []
        self.setMinimumSize(400, 400)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect()
        cx, cy = rect.center().x(), rect.center().y()
        radius = min(rect.width(), rect.height()) * 0.40
        
        # Background gradient
        bg = QRadialGradient(QPointF(cx, cy), radius * 2.0)
        bg.setColorAt(0.0, QColor(10, 12, 16))
        bg.setColorAt(1.0, QColor(6, 8, 12, 0))
        p.fillRect(rect, bg)
        
        # Quantum grid
        self.draw_grid(p, cx, cy, radius)
        
        # Rotating rings (more rings for fuller look)
        rings = [
            (radius * 1.05, 10.0, 0.00, QColor(0, 220, 255, 240)),
            (radius * 0.88, 8.0, 0.15, QColor(255, 100, 200, 230)),
            (radius * 0.74, 6.5, 0.30, QColor(150, 100, 255, 220)),
            (radius * 0.61, 5.0, 0.45, QColor(100, 255, 200, 210)),
            (radius * 0.49, 4.0, 0.60, QColor(255, 200, 100, 200)),
            (radius * 0.38, 3.0, 0.75, QColor(200, 150, 255, 190)),
        ]
        
        for r, w, off, col in rings:
            self.draw_ring(p, QPointF(cx, cy), r, w, off, col)
        
        # Energy core
        self.draw_core(p, cx, cy, radius * 0.18)
        
        # Update and draw particles
        self.update_particles(p, cx, cy, radius)
        
        # Center JARVIS text with glow
        self.draw_text_with_glow(p, rect, cx, cy)
        
    def draw_text_with_glow(self, p, rect, cx, cy):
        """Draw JARVIS text with multi-layer glow effect"""
        # Outer glow layers
        for i in range(5, 0, -1):
            alpha = int(40 / i)
            p.setPen(QColor(0, 200, 255, alpha))
            font = QFont("Segoe UI", 52 + i * 2, QFont.Black)
            p.setFont(font)
            p.drawText(rect, Qt.AlignCenter, "JARVIS")
        
        # Main text with gradient
        path = QPainterPath()
        font = QFont("Segoe UI", 52, QFont.Black)
        path.addText(cx - 120, cy + 18, font, "JARVIS")
        
        text_grad = QLinearGradient(cx - 120, cy - 20, cx + 120, cy + 20)
        text_grad.setColorAt(0.0, QColor(100, 220, 255))
        text_grad.setColorAt(0.5, QColor(255, 255, 255))
        text_grad.setColorAt(1.0, QColor(100, 200, 255))
        
        p.setPen(QPen(QColor(0, 150, 255), 2))
        p.setBrush(text_grad)
        p.drawPath(path)
        
    def draw_grid(self, p, cx, cy, radius):
        """Draw quantum grid"""
        p.setPen(QPen(QColor(0, 100, 150, 30), 1))
        grid_size = 25
        for i in range(-20, 21):
            x = cx + i * grid_size
            if abs(i * grid_size) <= radius * 1.2:
                y_extent = math.sqrt(max(0, (radius * 1.2)**2 - (i * grid_size)**2))
                p.drawLine(QPointF(x, cy - y_extent), QPointF(x, cy + y_extent))
        for i in range(-20, 21):
            y = cy + i * grid_size
            if abs(i * grid_size) <= radius * 1.2:
                x_extent = math.sqrt(max(0, (radius * 1.2)**2 - (i * grid_size)**2))
                p.drawLine(QPointF(cx - x_extent, y), QPointF(cx + x_extent, y))
    
    def draw_ring(self, p, center, radius, width, offset, color):
        """Draw animated ring with segments"""
        cx, cy = center.x(), center.y()
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        
        # Draw ring segments
        for i in range(3):
            start = (self.phase + offset + i * 0.33) * 360.0
            span = 105.0
            
            grad = QConicalGradient(center, start)
            grad.setColorAt(0, QColor(color.red(), color.green(), color.blue(), 0))
            grad.setColorAt(0.3, color)
            grad.setColorAt(0.7, color)
            grad.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
            
            pen = QPen(grad, width)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, int(-start * 16), int(-span * 16))
        
        # Energy dots
        p.setPen(Qt.NoPen)
        dots = 36
        for k in range(dots):
            t = (k / dots + self.phase * 0.1 + offset) % 1.0
            ang = t * 2 * math.pi
            d = radius - width * 1.8
            x = cx + math.cos(ang) * d
            y = cy + math.sin(ang) * d
            a = int(120 * smoothstep(0.0, 1.0, 1.0 - abs(0.5 - t) * 2)) + 60
            p.setBrush(QColor(color.red(), color.green(), color.blue(), a))
            p.drawEllipse(QPointF(x, y), 2.8, 2.8)
    
    def draw_core(self, p, cx, cy, radius):
        """Draw pulsing energy core"""
        # Outer glow layers
        for i in range(5):
            glow_r = radius * (1 + i * 0.5)
            alpha = int(140 / (i + 1))
            grad = QRadialGradient(QPointF(cx, cy), glow_r)
            grad.setColorAt(0, QColor(255, 255, 255, alpha))
            grad.setColorAt(0.3, QColor(100, 220, 255, alpha // 2))
            grad.setColorAt(1, QColor(0, 150, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawEllipse(QPointF(cx, cy), glow_r, glow_r)
        
        # Pulsing core
        pulse = 0.82 + 0.18 * math.sin(self.phase * 3)
        core_r = radius * pulse
        core_grad = QRadialGradient(QPointF(cx, cy), core_r)
        core_grad.setColorAt(0, QColor(255, 255, 255, 255))
        core_grad.setColorAt(0.4, QColor(120, 230, 255, 240))
        core_grad.setColorAt(1, QColor(0, 200, 255, 200))
        p.setBrush(core_grad)
        p.drawEllipse(QPointF(cx, cy), core_r, core_r)
    
    def update_particles(self, p, cx, cy, radius):
        """Update and draw particles"""
        # Spawn particles
        if random.random() < 0.25:
            angle = random.uniform(0, 2 * math.pi)
            dist = random.uniform(radius * 0.25, radius * 0.95)
            px = cx + math.cos(angle) * dist
            py = cy + math.sin(angle) * dist
            self.particles.append(Particle(px, py))
        
        # Update and draw
        p.setPen(Qt.NoPen)
        for particle in self.particles[:]:
            if not particle.update(0.016):
                self.particles.remove(particle)
                continue
            
            color = QColor.fromHsvF(particle.color_shift / 360, 1, 1, particle.life)
            p.setBrush(color)
            p.drawEllipse(QPointF(particle.x, particle.y), particle.size, particle.size)

class TitleBar(QFrame):
    def __init__(self, title):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: rgba(12, 16, 22, 220); 
                border-bottom: 2px solid rgba(0,200,255,50); 
            } 
            QLabel { color:#00E5FF; font-weight:800; }
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lbl = QLabel(title)
        lbl.setFont(QFont("Segoe UI", 13, QFont.Bold))
        lay.addWidget(lbl)
        lay.addStretch()

class TextInputPanel(QFrame):
    """Compact text input panel for chat with JARVIS"""
    
    message_sent = Signal(str)  # Signal to emit when message is sent
    
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame { 
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(10,15,25,250), stop:1 rgba(15,20,30,250));
                border-radius: 12px; 
                border: 2px solid rgba(0,200,255,80);
            }
        """)
        self.setFixedHeight(80)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(12)
        
        # Chat icon/status
        self.status_icon = QLabel("💬")
        self.status_icon.setStyleSheet("font-size: 20px;")
        layout.addWidget(self.status_icon)
        
        # Input field
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Type your message to JARVIS...")
        self.input_field.setStyleSheet("""
            QLineEdit {
                background: rgba(20,30,45,200);
                border: 1px solid rgba(0,200,255,60);
                border-radius: 8px;
                padding: 12px 15px;
                color: #E0E8F0;
                font-size: 13px;
                font-family: 'Segoe UI';
            }
            QLineEdit:focus {
                border: 2px solid rgba(0,220,255,150);
                background: rgba(25,35,50,220);
            }
        """)
        self.input_field.returnPressed.connect(self._send_message)
        layout.addWidget(self.input_field, 1)
        
        # Send button
        self.send_btn = QPushButton("⚡ Send")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(0,200,255,200), stop:1 rgba(0,150,255,200));
                border: none;
                border-radius: 8px;
                padding: 12px 25px;
                color: #0a0a15;
                font-size: 13px;
                font-weight: bold;
                font-family: 'Segoe UI';
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(0,220,255,255), stop:1 rgba(0,180,255,255));
            }
            QPushButton:pressed {
                background: rgba(0,150,200,200);
            }
        """)
        self.send_btn.clicked.connect(self._send_message)
        layout.addWidget(self.send_btn)
        
        # Response display (compact)
        self.response_label = QLabel("Ready to assist, Sir.")
        self.response_label.setStyleSheet("""
            color: #00FFD0;
            font-size: 11px;
            font-family: 'Consolas';
            padding: 5px 10px;
        """)
        self.response_label.setWordWrap(True)
        self.response_label.setMaximumWidth(400)
        layout.addWidget(self.response_label)
        
        self.processing = False
        
    def _send_message(self):
        """Handle sending a message"""
        if self.processing:
            return
            
        text = self.input_field.text().strip()
        if not text:
            return
        
        self.input_field.clear()
        self.status_icon.setText("⏳")
        self.response_label.setText("Processing...")
        self.processing = True
        
        # Emit signal for external handling
        self.message_sent.emit(text)
        
        # Process in background thread
        from threading import Thread
        Thread(target=self._process_message, args=(text,), daemon=True).start()
        
    def _process_message(self, text: str):
        """Process the message (runs in background thread)"""
        try:
            # Try to use reasoning module
            from app.core.reasoning import process_query
            response = process_query(text)
        except ImportError:
            response = "Voice mode required for full AI capabilities. Say 'Hey JARVIS' or use mic."
        except Exception as e:
            response = f"Error: {str(e)[:50]}"
        
        # Update UI in main thread
        from PySide6.QtCore import QMetaObject, Qt as QtCore_Qt, Q_ARG
        QMetaObject.invokeMethod(
            self, "_show_response",
            QtCore_Qt.QueuedConnection,
            Q_ARG(str, response)
        )
    
    def _show_response(self, response: str):
        """Show response (called in main thread)"""
        # Truncate for compact display
        if len(response) > 100:
            display = response[:97] + "..."
        else:
            display = response
        
        self.response_label.setText(display)
        self.status_icon.setText("💬")
        self.processing = False
        
    def set_response(self, text: str):
        """External method to set response text"""
        self._show_response(text)


class JarvisHUD(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("J.A.R.V.I.S HUD - Ultimate AI Interface")
        self.resize(1600, 900)
        self.setStyleSheet("background-color: #050a10;")
        self.start_time = time.monotonic()

        top = TitleBar("J.A.R.V.I.S INTERFACE - ULTIMATE ENHANCED VISION SYSTEM")
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(10)
        root.addWidget(top)

        # Main grid layout: 3 columns
        body = QGridLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)

        # ========== LEFT COLUMN ==========
        left_col = QVBoxLayout()
        left_col.setSpacing(12)
        
        # System profiles
        self.cpu_util = NeonBar("CPU UTILIZATION", init=65, style='rainbow')
        self.cpu_temp = NeonBar("CPU TEMPERATURE", init=62, style='fire', unit='°C')
        self.battery = NeonBar("BATTERY LEVEL", init=72, style='green')
        leftCard = StatCard("💻 SYSTEM PROFILES", [self.cpu_util, self.cpu_temp, self.battery])
        left_col.addWidget(leftCard)
        
        # System info
        self.sys_info = SystemInfoCard()
        left_col.addWidget(self.sys_info)
        
        # Camera at bottom-left
        self.camera_view = CompactCameraWidget()
        left_col.addWidget(self.camera_view)
        
        left_wrap = QWidget()
        left_wrap.setLayout(left_col)
        body.addWidget(left_wrap, 0, 0, 1, 1)

        # ========== CENTER COLUMN (QUANTUM CORE) ==========
        self.core = QuantumCore()
        body.addWidget(self.core, 0, 1, 1, 1)

        # ========== RIGHT COLUMN ==========
        right_col = QVBoxLayout()
        right_col.setSpacing(12)
        
        # Storage stats
        self.mem = NeonBar("MEMORY USAGE", init=50, style='pink')
        self.disk = NeonBar("DISK USAGE", init=75, style='green')
        rightCard = StatCard("💾 STORAGE STATS", [self.mem, self.disk])
        right_col.addWidget(rightCard)
        
        # Vision stats
        self.vision_stats = VisionStatsCard()
        right_col.addWidget(self.vision_stats)
        
        # Network
        self.net = NetworkStats()
        right_col.addWidget(self.net)
        
        # Clock
        self.clock = ClockCard()
        right_col.addWidget(self.clock)
        
        right_wrap = QWidget()
        right_wrap.setLayout(right_col)
        body.addWidget(right_wrap, 0, 2, 1, 1)
        
        # Column proportions: left=1, center=2.5, right=1
        body.setColumnStretch(0, 1)
        body.setColumnStretch(1, 3)
        body.setColumnStretch(2, 1)
        
        # ========== BOTTOM: TEXT INPUT BAR ==========
        self.text_input = TextInputPanel()
        root.addWidget(self.text_input)

        # Timers
        self.animTimer = QTimer(self)
        self.animTimer.timeout.connect(self.animate)
        self.animTimer.start(16)
        
        self.statTimer = QTimer(self)
        self.statTimer.timeout.connect(self.sampleStats)
        self.statTimer.start(1000)
        
        self.clockTimer = QTimer(self)
        self.clockTimer.timeout.connect(self.tick)
        self.clockTimer.start(1000)

        self.last_bytes = None
        self.packet_count = 0
        self.sampleStats()
        self.tick()

    def animate(self):
        """Animation loop"""
        self.core.phase = (self.core.phase + 0.008) % 1.0
        self.core.update()
        
        # Animate bars
        for bar in [self.cpu_util, self.cpu_temp, self.battery, self.mem, self.disk]:
            bar.pulse_phase += 0.05
            bar.update()

    def tick(self):
        """Clock tick"""
        uptime = time.monotonic() - self.start_time
        self.clock.tick(uptime)

    def sampleStats(self):
        """Sample system statistics"""
        # CPU utilization
        try:
            cpu = psutil.cpu_percent(interval=None) if psutil else random.uniform(10, 85)
        except:
            cpu = random.uniform(10, 85)
        self.cpu_util.setValue(cpu)
        
        # CPU temperature
        temp_c = None
        if psutil:
            try:
                temps = psutil.sensors_temperatures()
                if temps:
                    for k, v in temps.items():
                        if v:
                            temp_c = v[0].current
                            break
            except:
                temp_c = None
        
        if temp_c is None:
            temp_c = 48 + 12 * math.sin(time.time() / 6.5) + random.uniform(-2, 2)
        
        self.cpu_temp.setValue(clamp(temp_c, 0, 100))
        
        # Battery
        batt_pct = None
        if psutil and hasattr(psutil, "sensors_battery"):
            try:
                b = psutil.sensors_battery()
                if b:
                    batt_pct = b.percent
            except:
                batt_pct = None
        
        if batt_pct is None:
            batt_pct = 70 + 8 * math.sin(time.time() / 10.0) + random.uniform(-4, 4)
        
        self.battery.setValue(clamp(batt_pct, 0, 100))
        
        # Memory
        try:
            mem_pct = psutil.virtual_memory().percent if psutil else random.uniform(25, 85)
        except:
            mem_pct = random.uniform(25, 85)
        self.mem.setValue(mem_pct)
        
        # Disk
        try:
            disk_pct = psutil.disk_usage('/').percent if psutil else random.uniform(15, 88)
        except:
            disk_pct = random.uniform(15, 88)
        self.disk.setValue(disk_pct)
        
        # Network stats
        if psutil:
            try:
                addrs = psutil.net_if_addrs()
                ip = "0.0.0.0"
                for _, arr in addrs.items():
                    for a in arr:
                        if (hasattr(a, 'family') and hasattr(a, 'address') and 
                            str(a.address).count('.') == 3 and 
                            not a.address.startswith("169.254") and
                            not a.address.startswith("127.")):
                            ip = a.address
                            break
                    if ip != "0.0.0.0":
                        break
                self.net.ip.setText(f"IP: {ip}")
            except:
                self.net.ip.setText("IP: Unavailable")
            
            try:
                io = psutil.net_io_counters()
                nowb = (io.bytes_sent, io.bytes_recv)
                packets = io.packets_sent + io.packets_recv
                
                if self.last_bytes:
                    up = (nowb[0] - self.last_bytes[0]) / 1024.0 / 1024.0
                    down = (nowb[1] - self.last_bytes[1]) / 1024.0 / 1024.0
                    self.net.up.setText(f"Upload: {up:.2f} MB/s")
                    self.net.down.setText(f"Download: {down:.2f} MB/s")
                
                self.net.packets.setText(f"Packets: {packets:,}")
                self.last_bytes = nowb
                self.packet_count = packets
            except:
                pass
        else:
            self.net.ip.setText("IP: 192.168.1.100")
            self.net.up.setText(f"Upload: {random.uniform(0.1, 2.5):.2f} MB/s")
            self.net.down.setText(f"Download: {random.uniform(1.0, 15.0):.2f} MB/s")
            self.packet_count += random.randint(100, 1000)
            self.net.packets.setText(f"Packets: {self.packet_count:,}")
        
        # Update vision stats
        if hasattr(self.camera_view, 'vision_system'):
            vision_stats = self.camera_view.vision_system.get_stats()
            vision_stats['known_faces'] = len(self.camera_view.vision_system.known_faces)
            self.vision_stats.update_stats(vision_stats)

    def closeEvent(self, event):
        """Handle window close"""
        # Show closing screen before exiting
        self._show_closing_screen()
        self.camera_view.stop_camera()
        event.accept()
    
    def _show_closing_screen(self):
        """Show animated closing screen"""
        # Create overlay for closing animation
        try:
            closing = ClosingScreen(self)
            closing.exec()
        except:
            pass  # If closing screen fails, just close


# ═══════════════════════════════════════════════════════════════════════════════
# SPLASH SCREEN
# ═══════════════════════════════════════════════════════════════════════════════

class SplashScreen(QWidget):
    """Animated JARVIS startup splash screen"""
    
    finished = Signal()
    
    ASCII_LOGO = """
     ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
     ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
     ██║███████║██████╔╝██║   ██║██║███████╗
██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
 ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
    """
    
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(550, 400)
        
        # Center on screen
        screen = QApplication.primaryScreen().geometry()
        self.move((screen.width() - 550) // 2, (screen.height() - 400) // 2)
        
        self.progress = 0
        self.status_text = "Initializing..."
        
        # Animation timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(30)
        
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        
        # Background
        p.setPen(Qt.NoPen)
        grad = QRadialGradient(self.width()/2, self.height()/2, 300)
        grad.setColorAt(0, QColor(15, 20, 35, 250))
        grad.setColorAt(1, QColor(5, 8, 15, 250))
        p.setBrush(grad)
        p.drawRoundedRect(self.rect(), 20, 20)
        
        # Border glow
        border_pen = QPen(QColor(0, 200, 255, 150), 2)
        p.setPen(border_pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 18, 18)
        
        # Logo
        p.setPen(QColor(0, 220, 255))
        p.setFont(QFont("Consolas", 7, QFont.Bold))
        p.drawText(self.rect().adjusted(0, 30, 0, 0), Qt.AlignHCenter | Qt.AlignTop, self.ASCII_LOGO)
        
        # Subtitle
        p.setPen(QColor(150, 180, 200))
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(self.rect().adjusted(0, 180, 0, 0), Qt.AlignHCenter | Qt.AlignTop, 
                   "Just A Rather Very Intelligent System")
        
        # Progress bar background
        bar_rect = QRectF(50, 280, self.width() - 100, 8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(30, 40, 60))
        p.drawRoundedRect(bar_rect, 4, 4)
        
        # Progress bar fill
        fill_width = bar_rect.width() * (self.progress / 100.0)
        fill_rect = QRectF(bar_rect.x(), bar_rect.y(), fill_width, bar_rect.height())
        grad = QLinearGradient(fill_rect.topLeft(), fill_rect.topRight())
        grad.setColorAt(0, QColor(0, 200, 255))
        grad.setColorAt(1, QColor(0, 255, 200))
        p.setBrush(grad)
        p.drawRoundedRect(fill_rect, 4, 4)
        
        # Status text
        p.setPen(QColor(100, 140, 170))
        p.setFont(QFont("Consolas", 9))
        p.drawText(self.rect().adjusted(0, 300, 0, 0), Qt.AlignHCenter | Qt.AlignTop, self.status_text)
        
        # Version
        p.setPen(QColor(80, 100, 120))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(self.rect().adjusted(0, 0, 0, -15), Qt.AlignHCenter | Qt.AlignBottom,
                   "v2.0 | Created by Shaik Irfan Basha")
        
    def _animate(self):
        """Animate progress"""
        self.progress += 2
        
        if self.progress < 25:
            self.status_text = "Initializing core systems..."
        elif self.progress < 50:
            self.status_text = "Loading AI modules..."
        elif self.progress < 75:
            self.status_text = "Preparing vision system..."
        elif self.progress < 100:
            self.status_text = "Starting interface..."
        else:
            self.status_text = "Ready!"
            self.timer.stop()
            QTimer.singleShot(300, self._finish)
        
        self.update()
        
    def _finish(self):
        self.finished.emit()
        self.close()


# ═══════════════════════════════════════════════════════════════════════════════
# SETUP WIZARD (API Keys)
# ═══════════════════════════════════════════════════════════════════════════════

class SetupWizard(QWidget):
    """API Key setup wizard"""
    
    finished = Signal(bool)  # True if setup completed, False if skipped
    
    REQUIRED_KEYS = [
        ("GOOGLE_API_KEY", "Google AI API Key", "Required for Gemini AI"),
        ("LIVEKIT_URL", "LiveKit URL", "WebSocket URL (wss://...)"),
        ("LIVEKIT_API_KEY", "LiveKit API Key", "From LiveKit dashboard"),
        ("LIVEKIT_API_SECRET", "LiveKit API Secret", "From LiveKit dashboard"),
    ]
    
    OPTIONAL_KEYS = [
        ("OPENWEATHER_API_KEY", "OpenWeather API Key", "For weather info"),
        ("STABILITY_API_KEY", "Stability AI Key", "For image generation"),
    ]
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JARVIS Setup")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setFixedSize(550, 600)
        self.setStyleSheet("background: #0d1117;")
        
        # Center
        screen = QApplication.primaryScreen().geometry()
        self.move((screen.width() - 550) // 2, (screen.height() - 600) // 2)
        
        self.entries = {}
        self._create_ui()
        
    def _create_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 20, 25, 20)
        layout.setSpacing(12)
        
        # Header
        title = QLabel("⚡ JARVIS Setup")
        title.setStyleSheet("color: #00d4ff; font-size: 26px; font-weight: bold;")
        layout.addWidget(title)
        
        subtitle = QLabel("Configure your API keys to get started")
        subtitle.setStyleSheet("color: #8b949e; font-size: 11px;")
        layout.addWidget(subtitle)
        
        # Scroll area for fields
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(8)
        
        # Required section
        req_title = QLabel("🔑 Required API Keys")
        req_title.setStyleSheet("color: #00d4ff; font-size: 14px; font-weight: bold; margin-top: 10px;")
        content_layout.addWidget(req_title)
        
        for key, name, desc in self.REQUIRED_KEYS:
            self._add_field(content_layout, key, name + " *", desc)
        
        # Optional section
        opt_title = QLabel("⚙️ Optional API Keys")
        opt_title.setStyleSheet("color: #8b949e; font-size: 14px; font-weight: bold; margin-top: 15px;")
        content_layout.addWidget(opt_title)
        
        for key, name, desc in self.OPTIONAL_KEYS:
            self._add_field(content_layout, key, name, desc)
        
        content_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        
        skip_btn = QPushButton("Skip")
        skip_btn.setStyleSheet("""
            QPushButton { background: #21262d; color: #8b949e; border: 1px solid #30363d;
                          border-radius: 6px; padding: 10px 20px; font-size: 12px; }
            QPushButton:hover { background: #30363d; }
        """)
        skip_btn.clicked.connect(lambda: self._finish(False))
        btn_layout.addWidget(skip_btn)
        
        btn_layout.addStretch()
        
        save_btn = QPushButton("💾 Save & Continue")
        save_btn.setStyleSheet("""
            QPushButton { background: #00d4ff; color: #0d1117; border: none;
                          border-radius: 6px; padding: 10px 25px; font-size: 13px; font-weight: bold; }
            QPushButton:hover { background: #00e5ff; }
        """)
        save_btn.clicked.connect(self._save)
        btn_layout.addWidget(save_btn)
        
        layout.addLayout(btn_layout)
        
    def _add_field(self, layout, key, label, desc):
        """Add an API key input field"""
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #c9d1d9; font-size: 12px;")
        layout.addWidget(lbl)
        
        desc_lbl = QLabel(desc)
        desc_lbl.setStyleSheet("color: #6e7681; font-size: 10px;")
        layout.addWidget(desc_lbl)
        
        entry = QLineEdit()
        entry.setStyleSheet("""
            QLineEdit { background: #161b22; border: 1px solid #30363d; border-radius: 6px;
                        padding: 10px; color: #c9d1d9; font-size: 12px; }
            QLineEdit:focus { border-color: #00d4ff; }
        """)
        entry.setPlaceholderText(f"Enter {key}...")
        
        # Pre-fill existing
        import os
        existing = os.getenv(key, "")
        if existing:
            entry.setText(existing)
        
        layout.addWidget(entry)
        self.entries[key] = entry
        
    def _save(self):
        """Save configuration"""
        # Validate required
        missing = []
        for key, name, _ in self.REQUIRED_KEYS:
            if not self.entries[key].text().strip():
                missing.append(name.replace(" *", ""))
        
        if missing:
            QMessageBox.warning(self, "Missing Keys", f"Please fill in:\n\n• " + "\n• ".join(missing))
            return
        
        # Build .env
        content = "# JARVIS Configuration\n\n"
        for key, _, _ in self.REQUIRED_KEYS + self.OPTIONAL_KEYS:
            val = self.entries[key].text().strip()
            if val:
                content += f"{key}={val}\n"
        
        content += '\nUSER_NAME="User"\nUSER_ID="user_01"\n'
        
        # Save
        try:
            env_path = self._get_env_path()
            with open(env_path, 'w', encoding='utf-8') as f:
                f.write(content)
            self._finish(True)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save: {e}")
            
    def _get_env_path(self):
        if getattr(sys, 'frozen', False):
            return Path(sys.executable).parent / '.env'
        return Path(__file__).parent.parent.parent / '.env'
        
    def _finish(self, success):
        self.finished.emit(success)
        self.close()


# ═══════════════════════════════════════════════════════════════════════════════
# CLOSING SCREEN
# ═══════════════════════════════════════════════════════════════════════════════

from PySide6.QtWidgets import QDialog

class ClosingScreen(QDialog):
    """Animated closing screen"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(400, 200)
        
        # Center
        if parent:
            geo = parent.geometry()
            self.move(geo.x() + (geo.width() - 400) // 2, 
                      geo.y() + (geo.height() - 200) // 2)
        
        self.opacity = 1.0
        self.phase = 0
        
        # Animation
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(30)
        
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        
        # Background
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(10, 15, 25, int(230 * self.opacity)))
        p.drawRoundedRect(self.rect(), 15, 15)
        
        # Border
        p.setPen(QPen(QColor(0, 200, 255, int(150 * self.opacity)), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 13, 13)
        
        # Text
        p.setPen(QColor(0, 220, 255, int(255 * self.opacity)))
        p.setFont(QFont("Segoe UI", 18, QFont.Bold))
        p.drawText(self.rect().adjusted(0, 50, 0, 0), Qt.AlignHCenter | Qt.AlignTop, "Goodbye, Sir.")
        
        p.setPen(QColor(150, 180, 200, int(200 * self.opacity)))
        p.setFont(QFont("Segoe UI", 11))
        p.drawText(self.rect().adjusted(0, 90, 0, 0), Qt.AlignHCenter | Qt.AlignTop, 
                   "JARVIS shutting down...")
        
        # Animated dots
        dots = "." * (1 + (self.phase % 3))
        p.drawText(self.rect().adjusted(0, 120, 0, 0), Qt.AlignHCenter | Qt.AlignTop, dots)
        
    def _animate(self):
        self.phase += 1
        if self.phase > 40:
            self.opacity -= 0.05
            if self.opacity <= 0:
                self.timer.stop()
                self.accept()
        self.update()


# ═══════════════════════════════════════════════════════════════════════════════
# APPLICATION CONTROLLER
# ═══════════════════════════════════════════════════════════════════════════════

def check_api_keys() -> bool:
    """Check if required API keys are configured"""
    import os
    from dotenv import load_dotenv
    
    # Find .env path
    if getattr(sys, 'frozen', False):
        env_path = Path(sys.executable).parent / '.env'
    else:
        env_path = Path(__file__).parent.parent.parent / '.env'
    
    if not env_path.exists():
        return False
    
    load_dotenv(env_path)
    required = ["GOOGLE_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"]
    return all(os.getenv(key) for key in required)


def launch_gui():
    """
    Complete JARVIS launch with:
    1. Splash screen
    2. Setup wizard (if needed)
    3. Main HUD
    4. Closing screen on exit
    """
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    
    app.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app.setStyle('Fusion')
    
    # State tracking
    state = {'setup_done': False, 'hud': None}
    
    def after_splash():
        """Called after splash completes"""
        if not check_api_keys():
            # Show setup wizard
            wizard = SetupWizard()
            wizard.finished.connect(after_setup)
            wizard.show()
        else:
            start_hud()
    
    def after_setup(success):
        """Called after setup wizard"""
        if success:
            # Reload env
            from dotenv import load_dotenv
            if getattr(sys, 'frozen', False):
                env_path = Path(sys.executable).parent / '.env'
            else:
                env_path = Path(__file__).parent.parent.parent / '.env'
            load_dotenv(env_path, override=True)
        start_hud()
    
    def start_hud():
        """Start the main HUD"""
        state['hud'] = JarvisHUD()
        state['hud'].show()
    
    # Start with splash
    splash = SplashScreen()
    splash.finished.connect(after_splash)
    splash.show()
    
    return app.exec()


def main():
    """Standalone entry point"""
    sys.exit(launch_gui())


if __name__ == "__main__":
    main()