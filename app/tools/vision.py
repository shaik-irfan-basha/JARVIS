

import cv2
import numpy as np
import threading
import queue
import time
import json
from collections import deque
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime
import pickle
from pathlib import Path
import sys
import multiprocessing
from multiprocessing.managers import Namespace 

# --- Dependency Check & Core Imports ---
try:
    from cryptography.fernet import Fernet
except ImportError:
    Fernet = None
    print("Warning: 'cryptography' library not found. Face DB encryption will be disabled.")
try:
    from app.utils.logger import logger
    from app.utils.config import config
except ImportError:
    import logging
    # Fallback logger setup
    logger = logging.getLogger(__name__)
    if not logger.hasHandlers():
        log_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        log_handler = logging.StreamHandler(sys.stdout) # Log to console
        log_handler.setFormatter(log_formatter)
        logger.addHandler(log_handler)
        logger.setLevel(logging.INFO)
    logger.critical("CRITICAL: Could not import utils. Fallback logger active.")
    logger.critical("config.yaml will NOT be loaded.")
    class DummyConfig: get = lambda self, key, default=None: default
    config = DummyConfig()


# --- Data Structures ---
@dataclass
class DetectionResult:
    type: str; confidence: float; bbox: Tuple[int, int, int, int]; label: str; metadata: Dict = None

# --- Vision System Class ---
class VisionSystem:
    # ... (__init__ remains mostly the same, ensure config reads are correct) ...
    def __init__(self):
        self.config = config
        # Read settings using config.get, providing defaults
        self.target_fps = int(self.config.get('vision.fps', 30))
        self.resolution = tuple(self.config.get('vision.resolution', [640, 480]))
        self.camera_index = int(self.config.get('vision.camera_index', 0))
        self.enable_vision = self.config.get('vision.enabled', True)
        # Check specific module enable flags
        self.enable_face_recognition = self.config.get('vision.modules.face_recognition', True)
        self.enable_yolo = self.config.get('vision.modules.object_detection', False) # Matches common key 'object_detection'
        
        self.running = False
        self.capture = None
        # Local frame queue (optional, primarily for direct testing now)
        self.frame_queue = queue.Queue(maxsize=1) # Reduced size
        self.capture_thread = None
        
        # Models
        self.face_cascade = None
        self.eye_cascade = None
        self.face_recognizer = None
        self.yolo_net = None
        
        # Paths - Use absolute paths relative to project root
        project_root = Path(__file__).parent.parent.parent.resolve()
        output_dir = project_root / "output"
        
        self.face_db_path = output_dir / self.config.get('vision.face_database_path', 'faces.enc')
        self.snapshot_dir = output_dir / "snapshots"
        self.model_dir = Path(__file__).parent / 'models'
        
        self.known_faces = {}
        
        # Encryption
        self.use_encryption = self.config.get('privacy.encryption_enabled', True) and Fernet is not None
        self.encryption_key = self._get_encryption_key() if self.use_encryption else None
        
        # Performance
        self.use_gpu = self.config.get('vision.use_gpu', False) and cv2 and hasattr(cv2, 'cuda') and cv2.cuda.getCudaEnabledDeviceCount() > 0
        self.prev_frame_gray = None # For motion detection
        
        # Metrics
        self.metrics = {'frames_captured': 0, 'frames_processed': 0, 'avg_process_time': 0.0, 'current_fps': 0.0}
        self.last_metric_time = time.monotonic()
        self.processing_times = deque(maxlen=int(self.target_fps)) # Average over approx 1 second
        
        # Ensure directories exist
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        self.face_db_path.parent.mkdir(parents=True, exist_ok=True) # Ensure data/output exists

        # Initialize components
        self._initialize_models()
        self._load_face_db()
        logger.info(f"👁️ Vision System Initialized")
        logger.info(f"   Resolution: {self.resolution[0]}x{self.resolution[1]}, Target FPS: {self.target_fps}")
        logger.info(f"   GPU Acceleration: {'Enabled' if self.use_gpu else 'Disabled'}")
        logger.info(f"   Face Recognition: {'Enabled' if self.enable_face_recognition else 'Disabled'}")
        logger.info(f"   YOLO Detection: {'Enabled' if self.enable_yolo else 'Disabled'}")
        logger.info(f"   Face DB Encryption: {'Enabled' if self.use_encryption else 'Disabled'}")


    # ... (_get_encryption_key remains the same) ...
    def _get_encryption_key(self) -> Optional[bytes]:
        """Get or create encryption key"""
        if not Fernet: return None
        key_file = Path(__file__).parent.parent / 'data' / '.vision_key'
        key_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            if key_file.exists(): return key_file.read_bytes()
            else:
                key = Fernet.generate_key(); key_file.write_bytes(key); key_file.chmod(0o600)
                logger.info("Generated new encryption key for face database.")
                return key
        except Exception as e:
            logger.error(f"Failed to get/create encryption key: {e}. Disabling encryption.")
            self.use_encryption = False; return None

    def _initialize_models(self):
        """Load OpenCV and DNN models"""
        if not cv2: logger.error("OpenCV (cv2) not available."); return
        try: # Haar Cascades
            haar_path = cv2.data.haarcascades
            self.face_cascade = cv2.CascadeClassifier(str(Path(haar_path)/'haarcascade_frontalface_default.xml'))
            self.eye_cascade = cv2.CascadeClassifier(str(Path(haar_path)/'haarcascade_eye.xml'))
            if self.face_cascade.empty() or self.eye_cascade.empty(): raise IOError("Haar cascade file(s) missing.")
            logger.info("✅ Haar cascades loaded.")
        except Exception as e: logger.error(f"Failed to load Haar cascades: {e}"); self.face_cascade=None; self.eye_cascade=None
        if self.enable_face_recognition: # Face Recognizer
            try:
                if hasattr(cv2, 'face') and hasattr(cv2.face, 'LBPHFaceRecognizer_create'):
                    self.face_recognizer = cv2.face.LBPHFaceRecognizer_create()
                    logger.info("✅ LBPH Face Recognizer initialized.")
                else: logger.warning("cv2.face module not found. Face recognition disabled."); self.face_recognizer = None
            except Exception as e: logger.error(f"Failed to init face recognizer: {e}"); self.face_recognizer = None
        if self.enable_yolo: # YOLO
            try:
                # Use self.model_dir defined in __init__
                weights = self.model_dir / 'yolov4-tiny.weights'; cfg = self.model_dir / 'yolov4-tiny.cfg'
                names_path = self.model_dir / 'coco.names' # Also check for names file

                if weights.exists() and cfg.exists():
                    self.yolo_net = cv2.dnn.readNet(str(weights), str(cfg))
                    if self.use_gpu: self.yolo_net.setPreferableBackend(cv2.dnn.DNN_BACKEND_CUDA); self.yolo_net.setPreferableTarget(cv2.dnn.DNN_TARGET_CUDA)
                    logger.info(f"✅ YOLO loaded ({weights.name}). GPU Config: {self.use_gpu}")
                    # Load class names
                    self.yolo_class_names = []
                    if names_path.exists():
                        try: self.yolo_class_names = names_path.read_text().rstrip('\n').split('\n') ; logger.info(f"   Loaded {len(self.yolo_class_names)} YOLO class names.")
                        except Exception as name_err: logger.warning(f"   Could not read YOLO class names: {name_err}")
                    else: logger.warning(f"   YOLO class names file not found: {names_path}")

                else: logger.warning(f"YOLO weights/cfg not found in {self.model_dir}. Disabling YOLO."); self.enable_yolo = False
            except Exception as e: logger.error(f"Failed to load YOLO: {e}", exc_info=True); self.enable_yolo = False


    def start(self, shared_data: Namespace = None) -> bool:
        """Start the camera capture thread, passing shared data"""
        if not self.enable_vision: logger.info("👁️ Vision disabled."); return False
        if not cv2: logger.error("Cannot start: OpenCV missing."); return False
        if self.running: logger.warning("Vision already running."); return True

        logger.info(f"Attempting to open camera {self.camera_index}...")
        try:
             backends = [cv2.CAP_ANY, cv2.CAP_DSHOW, cv2.CAP_MSMF]
             for backend in backends:
                 self.capture = cv2.VideoCapture(self.camera_index, backend)
                 if self.capture and self.capture.isOpened(): break
                 else:
                     if self.capture: self.capture.release(); self.capture = None
                     logger.debug(f"Backend {backend} failed.")
             if not self.capture or not self.capture.isOpened(): raise IOError("All backends failed.")

             self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
             self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
             self.capture.set(cv2.CAP_PROP_FPS, self.target_fps)
             w=int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH)); h=int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
             fps_raw=self.capture.get(cv2.CAP_PROP_FPS); fps=fps_raw if fps_raw>0 else self.target_fps
             logger.info(f"📸 Camera opened: {w}x{h} @ {fps:.1f} FPS (Target: {self.target_fps})")

             self.running = True
             # Pass shared_data to the thread target
             self.capture_thread = threading.Thread(target=self._capture_loop, args=(shared_data,), name="VisionCaptureThread", daemon=True)
             self.capture_thread.start()
             logger.info("✅ Vision capture thread started.")
             return True
        except Exception as e:
             logger.error(f"Failed to open camera {self.camera_index}: {e}", exc_info=True)
             if self.capture: self.capture.release(); self.capture = None
             if shared_data: shared_data.vision_running = False # Update shared state on failure
             return False

    def _capture_loop(self, shared_data: Namespace = None):
        """Main camera capture loop, updates shared data"""
        target_interval = 1.0 / self.target_fps if self.target_fps > 0 else 0.033
        frame_read_failures = 0
        max_failures = 20
        analysis_counter = 0 # Counter to analyze less frequently
        analysis_frequency = max(1, int(self.target_fps / 5)) # Target ~5 analyses per second

        if shared_data:
            try: shared_data.vision_running = True; logger.info("Set shared_data.vision_running = True")
            except Exception as e: logger.error(f"Failed to set shared_data.vision_running: {e}")

        while self.running:
            if shared_data and shared_data.shutdown_flag.is_set():
                logger.info("Shutdown flag detected. Stopping capture loop."); self.running = False; break
            loop_start_time = time.monotonic()
            if not self.capture or not self.capture.isOpened():
                logger.error("Capture device lost. Stopping thread."); self.running = False; break

            try: ret, frame = self.capture.read()
            except Exception as read_err: logger.error(f"Camera read exception: {read_err}"); ret = False

            if ret and frame is not None:
                frame_read_failures = 0
                self.metrics['frames_captured'] += 1
                analysis_counter += 1
                current_analysis = None # Store analysis result for this frame

                # --- Analyze Frame (Periodically) ---
                perform_analysis_this_frame = (analysis_counter >= analysis_frequency)
                if perform_analysis_this_frame:
                    analysis_counter = 0 # Reset counter
                    try:
                        current_analysis = self.analyze_frame(frame, deep_analysis=False) # Light analysis often
                    except Exception as e:
                        logger.error(f"Error during analysis: {e}", exc_info=True)
                        current_analysis = None # Ensure it's None on error

                # --- Share Data (If shared_data provided) ---
                if shared_data:
                    try:
                        # Encode frame to JPEG
                        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85] # Slightly higher quality
                        result, encoded_jpeg = cv2.imencode('.jpg', frame, encode_param)
                        if result:
                            # Update shared namespace (this should be relatively fast)
                            shared_data.latest_jpeg_frame = encoded_jpeg.tobytes()
                            # Share analysis only if performed this frame
                            if perform_analysis_this_frame:
                                shared_data.latest_analysis = json.dumps(current_analysis) if current_analysis else None
                        else:
                            logger.warning("JPEG encoding failed."); shared_data.latest_jpeg_frame = None
                            if perform_analysis_this_frame: shared_data.latest_analysis = None
                    except cv2.error as cv_err:
                         logger.error(f"OpenCV error during encoding/sharing: {cv_err}"); shared_data.latest_jpeg_frame = None; shared_data.latest_analysis = None
                    except Exception as e:
                         logger.error(f"Error during data sharing: {e}", exc_info=True); shared_data.latest_jpeg_frame = None; shared_data.latest_analysis = None
                # --- End Share Data ---

            else: # Frame read failed
                 frame_read_failures += 1
                 logger.warning(f"Camera read failed ({frame_read_failures}/{max_failures}).")
                 if frame_read_failures >= max_failures: logger.error("Too many read failures. Stopping."); self.running = False; break
                 time.sleep(0.1)

            # --- FPS Control & Metric Update ---
            elapsed = time.monotonic() - loop_start_time
            sleep_time = max(0, target_interval - elapsed)
            if sleep_time > 0: time.sleep(sleep_time)
            now = time.monotonic()
            if now - self.last_metric_time >= 1.0:
                 interval = now - self.last_metric_time
                 self.metrics['current_fps'] = (self.metrics['frames_captured'] / interval) if interval > 0 else 0.0
                 self.metrics['frames_captured'] = 0
                 self.last_metric_time = now

        # --- Cleanup ---
        if self.capture: self.capture.release(); self.capture = None; logger.info("Camera capture released.")
        if shared_data:
            logger.info("Clearing shared vision data...")
            shared_data.vision_running = False
            shared_data.latest_jpeg_frame = None
            shared_data.latest_analysis = None
        logger.info("Vision capture thread stopped.")


    def get_frame(self, timeout: float = 0.05) -> Optional[np.ndarray]:
        """Get the latest raw frame from the local queue (if used)"""
        try: return self.frame_queue.get(block=True, timeout=timeout)
        except queue.Empty: return None
        except Exception as e: logger.error(f"Error getting frame from queue: {e}"); return None


    def analyze_frame(self, frame: np.ndarray, deep_analysis: bool = True) -> Dict:
        """Analyze a single frame"""
        # ... (analyze_frame logic remains mostly the same, ensure error handling) ...
        if not cv2 or frame is None or frame.size == 0: return {"error": "Invalid frame"}
        start_time = time.monotonic(); height, width = frame.shape[:2]
        analysis = {'timestamp': datetime.now().isoformat(), 'resolution': f"{width}x{height}", 'detections': [], 'faces': [], 'error': None}
        try: gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        except cv2.error as e: logger.error(f"Grayscale conversion error: {e}"); analysis['error'] = str(e); return analysis
        try: analysis['motion_detected'] = self._detect_motion(gray)
        except Exception as motion_err: logger.error(f"Motion detection error: {motion_err}"); analysis['motion_detected'] = False
        if self.enable_face_recognition and self.face_cascade:
             try:
                 face_results = self._detect_faces_haarcascade(frame, gray)
                 valid_face_results = [res for res in face_results if isinstance(res, DetectionResult)]
                 analysis['detections'].extend([self._detection_to_dict(f) for f in valid_face_results])
                 analysis['faces'] = [self._detection_to_dict(f) for f in valid_face_results] # Store dict version
             except Exception as face_err: logger.error(f"Face detection error: {face_err}", exc_info=True); analysis['error'] = f"Face detect err: {face_err}"
        if self.enable_yolo and self.yolo_net and deep_analysis:
             try:
                 object_results = self._detect_objects_yolo(frame)
                 valid_obj_results = [res for res in object_results if isinstance(res, DetectionResult)]
                 analysis['detections'].extend([self._detection_to_dict(o) for o in valid_obj_results])
             except Exception as yolo_err: logger.error(f"YOLO detection error: {yolo_err}", exc_info=True); analysis['error'] = f"YOLO err: {yolo_err}"
        analysis['brightness'] = float(np.mean(gray)) if gray is not None else 0.0
        analysis['contrast'] = float(np.std(gray)) if gray is not None else 0.0
        process_time = time.monotonic() - start_time
        self.processing_times.append(process_time)
        self.metrics['frames_processed'] += 1
        if self.processing_times:
            try: self.metrics['avg_process_time'] = sum(self.processing_times) / len(self.processing_times)
            except ZeroDivisionError: self.metrics['avg_process_time'] = 0.0
        return analysis # Return analysis even if sub-detections failed


    def _detect_motion(self, gray: np.ndarray) -> bool:
        """Simple motion detection"""
        # ... (remains the same) ...
        motion = False
        if self.prev_frame_gray is not None and self.prev_frame_gray.shape == gray.shape:
             try:
                 frame_diff = cv2.absdiff(self.prev_frame_gray, gray)
                 _, thresh = cv2.threshold(frame_diff, 30, 255, cv2.THRESH_BINARY)
                 motion_pixels = cv2.countNonZero(thresh)
                 motion_threshold = gray.shape[0] * gray.shape[1] * 0.005
                 motion = motion_pixels > motion_threshold
             except cv2.error as e: logger.warning(f"Motion detection error: {e}"); motion = False
        self.prev_frame_gray = gray.copy()
        return motion


    def _detect_faces_haarcascade(self, frame_color: np.ndarray, frame_gray: np.ndarray) -> List['DetectionResult']:
        """Detect faces using Haar cascades"""
        # ... (remains the same, ensures recognition_threshold is defined) ...
        results = []
        if self.face_cascade is None: return results
        face_threshold = self.config.get('vision.confidence_thresholds.face', 0.7)
        min_neighbors = max(1, int(5 * (1 + (1 - face_threshold))))
        recognition_threshold = 80 # Define threshold here

        try: faces = self.face_cascade.detectMultiScale(frame_gray, 1.1, min_neighbors, minSize=(40, 40))
        except cv2.error as e: logger.error(f"Face detectMultiScale error: {e}"); return []

        for (x, y, w, h) in faces:
            if w <= 0 or h <= 0 or y+h > frame_gray.shape[0] or x+w > frame_gray.shape[1]: continue
            face_roi_gray = frame_gray[y:y+h, x:x+w]
            identity = "Unknown"; confidence = 0.0
            if self.face_recognizer and self.known_faces and face_roi_gray.size > 0:
                 try:
                     face_resized = cv2.resize(face_roi_gray, (100, 100), interpolation=cv2.INTER_AREA)
                     label_id, confidence = self.face_recognizer.predict(face_resized)
                     if confidence < recognition_threshold and confidence >= 0:
                          names = list(self.known_faces.keys())
                          if 0 <= label_id < len(names): identity = names[label_id]
                          else: logger.warning(f"Invalid label ID {label_id}"); identity = "Unknown"
                     else: identity = "Unknown"
                 except Exception as pred_err: logger.error(f"Face prediction error: {pred_err}")
            metadata = {'eyes_detected': 0}
            if confidence >= 0: mapped_conf = max(0.0, 1.0 - (confidence / (recognition_threshold * 2)))
            else: mapped_conf = 0.0
            metadata['identity_confidence'] = mapped_conf
            if self.eye_cascade and face_roi_gray.size > 0:
                 try: eyes = self.eye_cascade.detectMultiScale(face_roi_gray, 1.1, 3, minSize=(15, 15)); metadata['eyes_detected'] = len(eyes)
                 except cv2.error as eye_err: logger.warning(f"Eye detection error: {eye_err}")
            bbox_tuple = (int(x), int(y), int(w), int(h))
            results.append(DetectionResult('face', mapped_conf, bbox_tuple, identity, metadata))
        return results

    def _detect_objects_yolo(self, frame: np.ndarray) -> List['DetectionResult']:
        """Detect objects using YOLO"""
        results = []
        if not self.yolo_net or not cv2:
            return results
        height, width = frame.shape[:2]
        input_size = (416, 416)
        try:
            blob = cv2.dnn.blobFromImage(frame, 1/255.0, input_size, swapRB=True, crop=False)
            self.yolo_net.setInput(blob)
            layer_names = self.yolo_net.getLayerNames()
            try: out_layer_indices = self.yolo_net.getUnconnectedOutLayers().flatten()
            except AttributeError:
                out_layer_indices = self.yolo_net.getUnconnectedOutLayers()
                if isinstance(out_layer_indices[0], (list, tuple, np.ndarray)): out_layer_indices = [i[0] for i in out_layer_indices]
            output_layers = [layer_names[i - 1] for i in out_layer_indices]
            outputs = self.yolo_net.forward(output_layers)

            conf_threshold = self.config.get('vision.confidence_thresholds.object', 0.6)
            nms_threshold = 0.4
            boxes, confidences, class_ids = [], [], []

            for output in outputs:
                for detection in output:
                    scores = detection[5:]
                    class_id = np.argmax(scores)
                    confidence = scores[class_id]
                    if confidence > conf_threshold:
                        cx, cy = int(detection[0]*width), int(detection[1]*height)
                        wb, hb = int(detection[2]*width), int(detection[3]*height)
                        xb, yb = int(cx-wb/2), int(cy-hb/2)
                        boxes.append([xb, yb, wb, hb])
                        confidences.append(float(confidence))
                        class_ids.append(int(class_id))

            indices = cv2.dnn.NMSBoxes(boxes, confidences, conf_threshold, nms_threshold)
            if isinstance(indices, (list, tuple, np.ndarray)) and len(indices) > 0:
                 if isinstance(indices[0], (list, tuple, np.ndarray)): indices = [i[0] for i in indices]

            if len(indices) > 0:
                 class_names = getattr(self, 'yolo_class_names', []) # Use loaded names if available
                 for i in indices:
                     x, y, w, h = boxes[i]
                     label = class_names[class_ids[i]] if class_names and 0 <= class_ids[i] < len(class_names) else f'id_{class_ids[i]}'
                     bbox_tuple = (int(max(0, x)), int(max(0, y)), int(max(0, w)), int(max(0, h)))
                     results.append(DetectionResult('object', confidences[i], bbox_tuple, label, {'class_id': int(class_ids[i])}))
        except cv2.error as cv_err: logger.error(f"YOLO OpenCV error: {cv_err}", exc_info=False)
        except Exception as e: logger.error(f"YOLO detection failed: {e}", exc_info=True)
        return results

    def _detection_to_dict(self, det: DetectionResult) -> Dict:
        """Convert DetectionResult to a dictionary"""
        try: return asdict(det)
        except Exception as e: logger.error(f"Failed to convert DetectionResult: {e}"); return {"type": "error", "error": str(e)}

    # ... (enroll_face, _retrain_recognizer, _save_face_db, _load_face_db remain the same) ...
    def enroll_face(self, name: str, frame: np.ndarray) -> bool:
        if not cv2 or not self.face_cascade or not self.face_recognizer: logger.error("Enroll fail: CV components missing."); return False
        if not name or name.strip() == "" or name == "Unknown": logger.warning("Enroll fail: Invalid name."); return False
        name = name.strip();
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.2, 5, minSize=(80, 80))
            if len(faces)==0: logger.warning("Enroll fail: No face found."); return False
            if len(faces)>1: logger.warning("Enroll fail: Multiple faces found."); return False
            x, y, w, h = faces[0]
            if w <= 0 or h <= 0: logger.warning("Enroll fail: Invalid face dimensions."); return False
            face_roi = gray[y:y+h, x:x+w]; face_encoding = cv2.resize(face_roi, (100, 100), interpolation=cv2.INTER_AREA)
            self.known_faces[name] = face_encoding; logger.info(f"Encoding added for '{name}'. Retraining...")
            if self._retrain_recognizer(): self._save_face_db(); logger.info(f"✅ Face '{name}' enrolled."); return True
            else:
                 if name in self.known_faces: del self.known_faces[name]
                 logger.error(f"Enroll failed: Retrain failed."); return False
        except Exception as e: logger.error(f"Enroll error: {e}", exc_info=True); return False

    def _retrain_recognizer(self) -> bool:
        if not self.face_recognizer: logger.error("Retrain fail: Recognizer missing."); return False
        if not self.known_faces: logger.info("No faces to train."); return True
        logger.debug(f"Retraining LBPH with {len(self.known_faces)} faces...")
        faces=[]; labels=[]; unique_names = sorted(list(self.known_faces.keys())); name_map={name: i for i, name in enumerate(unique_names)}
        for name, encoding in self.known_faces.items():
            if name in name_map: faces.append(encoding); labels.append(name_map[name])
            else: logger.warning(f"Skipping '{name}' during retrain (not in map).")
        if not faces or not labels: logger.warning("No valid faces/labels for training."); return True
        try: self.face_recognizer.train(faces, np.array(labels)); logger.info("✅ Recognizer retrained."); return True
        except Exception as e: logger.error(f"Recognizer training error: {e}", exc_info=True); return False

    def _save_face_db(self):
        logger.debug(f"Saving face DB to {self.face_db_path}...")
        try:
            temp_path = self.face_db_path.with_suffix(".tmp")
            data_to_save = pickle.dumps(self.known_faces)
            if self.use_encryption and self.encryption_key:
                 cipher = Fernet(self.encryption_key); encrypted_data = cipher.encrypt(data_to_save)
                 temp_path.write_bytes(encrypted_data)
            else: temp_path.write_bytes(data_to_save)
            temp_path.replace(self.face_db_path) # Atomic replace
            enc_status = "Encrypted" if self.use_encryption else "Unencrypted"
            logger.info(f"✅ {enc_status} face DB saved ({len(self.known_faces)} faces).")
        except Exception as e: logger.error(f"Failed to save face DB: {e}", exc_info=True)
        finally:
             if 'temp_path' in locals() and temp_path.exists():
                  try: temp_path.unlink(missing_ok=True) # Add missing_ok
                  except OSError: pass

    def _load_face_db(self):
        if not self.face_db_path.exists(): logger.info("No face DB file."); return
        logger.debug(f"Loading face DB from {self.face_db_path}...")
        try:
            raw_data = self.face_db_path.read_bytes();
            if not raw_data: raise ValueError("Face DB file empty.")
            data = None; decrypted = False
            if self.use_encryption and self.encryption_key:
                try: cipher = Fernet(self.encryption_key); data = cipher.decrypt(raw_data); decrypted = True; logger.debug("Face DB decrypted.")
                except Exception as decrypt_error: logger.warning(f"Failed decrypt ({decrypt_error}). Trying unencrypted.")
            if data is None: data = raw_data
            loaded_faces = pickle.loads(data)
            if isinstance(loaded_faces, dict):
                 self.known_faces = loaded_faces; enc_status = "Decrypted" if decrypted else "Unencrypted"
                 logger.info(f"✅ Loaded {len(self.known_faces)} faces ({enc_status}).")
                 if self.known_faces: self._retrain_recognizer()
            else: raise TypeError("Loaded face data invalid type.")
        except Exception as e: logger.error(f"Failed to load face DB: {e}", exc_info=True)


    def capture_snapshot(self, filename: Optional[str] = None) -> Optional[str]:
        # ... (remains the same) ...
        frame = self.get_frame(timeout=0.2)
        if frame is None or not cv2: logger.warning("Snapshot fail: No frame."); return None
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_filename = filename.strip() if filename else f"snapshot_{ts}.jpg"
        safe_filename = "".join(c for c in safe_filename if c.isalnum() or c in (' ', '.', '_', '-')).rstrip()
        if not safe_filename: safe_filename = f"snapshot_{ts}.jpg"
        output_path = self.snapshot_dir / safe_filename
        try:
            success = cv2.imwrite(str(output_path), frame)
            if success: logger.info(f"Snapshot saved: {output_path}"); return str(output_path)
            else: logger.error(f"Snapshot write failed: {output_path}"); return None
        except Exception as e: logger.error(f"Snapshot save error: {e}", exc_info=True); return None


    def stop(self):
        # ... (remains the same) ...
        if not self.running: logger.info("Vision stop: Already stopped."); return
        logger.info("Stopping vision system...")
        self.running = False
        while not self.frame_queue.empty():
            try: self.frame_queue.get_nowait()
            except queue.Empty: break
        if self.capture_thread and self.capture_thread.is_alive():
            logger.debug("Waiting for capture thread join...")
            self.capture_thread.join(timeout=2.0)
            if self.capture_thread.is_alive(): logger.warning("Capture thread join timed out.")
            else: logger.info("Capture thread joined.")
        else: logger.debug("Capture thread not running or already joined.")
        if self.capture and self.capture.isOpened(): self.capture.release(); logger.info("Camera released in stop().")
        self.capture = None; self.capture_thread = None
        logger.info("✅ Vision system stopped.")

    def get_stats(self) -> Dict:
        # ... (remains the same) ...
        stats = self.metrics.copy(); stats.update({'running': self.running,'target_fps': self.target_fps,'resolution': self.resolution,'known_faces': len(self.known_faces),'queue_size': self.frame_queue.qsize(),'gpu_enabled': self.use_gpu})
        return stats

# --- Singleton Access ---
_vision_system_instance = None
_vision_system_lock = threading.Lock()
def get_vision_system() -> Optional[VisionSystem]:
    # ... (remains the same) ...
    global _vision_system_instance
    if not cv2:
        if not hasattr(get_vision_system, "_cv2_error_logged"): logger.error("Vision system cannot be created: OpenCV (cv2) not found."); setattr(get_vision_system, "_cv2_error_logged", True)
        return None
    if _vision_system_instance is None:
        with _vision_system_lock:
            if _vision_system_instance is None:
                logger.info("Creating VisionSystem singleton instance...")
                try: _vision_system_instance = VisionSystem()
                except Exception as e: logger.critical(f"CRITICAL: Failed to initialize VisionSystem singleton: {e}", exc_info=True); _vision_system_instance = None
    return _vision_system_instance


# --- Standalone Startup Function (accepts shared_data) ---
def start_vision_standalone(shared_data: Namespace):
    """ Runs the vision system, updating shared data """
    logger.info("Starting Vision System Standalone Process...")
    vs = get_vision_system()
    if not vs:
        logger.critical("Failed to get vision system instance. Vision process cannot start.")
        if shared_data: shared_data.vision_running = False; shared_data.shutdown_flag.set() # Signal failure
        return

    # Pass shared_data when starting the internal thread
    if vs.start(shared_data=shared_data):
        logger.info("Vision system started. Monitoring shutdown flag.")
        try:
            # Keep process alive while checking shutdown flag
            while not shared_data.shutdown_flag.is_set():
                # Check if capture thread died unexpectedly
                if vs.capture_thread and not vs.capture_thread.is_alive() and vs.running:
                     logger.error("Capture thread died unexpectedly! Stopping vision process.")
                     shared_data.shutdown_flag.set() # Signal others
                     vs.running = False # Ensure internal flag is also false
                     break
                time.sleep(0.5)
            logger.info("Shutdown signal received or capture thread stopped.")
        except KeyboardInterrupt: logger.info("KeyboardInterrupt in vision process.")
        except Exception as standalone_err: logger.error(f"Error in vision standalone loop: {standalone_err}", exc_info=True)
        finally:
            logger.info("Stopping vision system from standalone function...")
            if vs: vs.stop() # Ensure stop is called (will clear shared_data)
            logger.info("Vision standalone process finished.")
    else:
        logger.error("Failed to start vision system (check config/camera).")
        shared_data.vision_running = False # Update shared state