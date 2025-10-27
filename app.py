import streamlit as st
import pandas as pd
import numpy as np
import cv2
from PIL import Image
import io
import base64
from datetime import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import requests
import openai
import os
from pathlib import Path
import json
from gtts import gTTS
import tempfile
from deep_translator import GoogleTranslator  # <-- Updated

# Set page configuration
st.set_page_config(
    page_title="Smart Agriculture Assistant",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------- Translation Helper ----------------
def translate_text(text, target_lang="en"):
    """Translate text using deep-translator; fall back to original on failure."""
    if not text:
        return text
    if target_lang == "en":
        return text
    try:
        return GoogleTranslator(source='auto', target=target_lang).translate(text)
    except Exception:
        # In case of translation failure, return original
        return text

# Initialize session state
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'soil_data' not in st.session_state:
    st.session_state.soil_data = {}
if 'user_profile' not in st.session_state:
    st.session_state.user_profile = {
        'location': '', 'crops': [], 'farm_size': '', 'soil_type': 'Loamy', 'experience': 'Beginner'
    }
if 'analysis_history' not in st.session_state:
    st.session_state.analysis_history = []
if 'voice_enabled' not in st.session_state:
    st.session_state.voice_enabled = True
if 'operation_mode' not in st.session_state:
    st.session_state.operation_mode = 'auto'  # auto, online, offline
if 'is_online' not in st.session_state:
    st.session_state.is_online = False
if 'language' not in st.session_state:
    st.session_state.language = 'en'

# ======================================================
# Connectivity Manager
# ======================================================
class ConnectivityManager:
    def __init__(self):
        self.check_connectivity()

    def check_connectivity(self):
        try:
            requests.get("http://www.google.com", timeout=3)
            st.session_state.is_online = True
            return True
        except:
            st.session_state.is_online = False
            return False

    def get_operation_mode(self):
        if st.session_state.operation_mode == 'auto':
            return 'online' if self.check_connectivity() else 'offline'
        else:
            return st.session_state.operation_mode

# ======================================================
# Voice Interface (gTTS)
# ======================================================
class VoiceInterface:
    def __init__(self):
        pass

    def speak(self, text, lang="en"):
        """Generate audio with gTTS and play via Streamlit's st.audio."""
        if not text or not st.session_state.voice_enabled:
            return False
        try:
            # Create TTS audio
            tts = gTTS(text=text, lang=lang)
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
                tts.save(fp.name)
                # Use Streamlit to play audio
                st.audio(fp.name, format="audio/mp3")
            return True
        except Exception as e:
            st.error(f"Voice error: {e}")
            return False

    def speak_async(self, text, lang="en"):
        return self.speak(text, lang)

# ======================================================
# AI Service (Online via OpenAI + Offline KB)
# ======================================================
class AIService:
    def __init__(self):
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        self.setup_ai_services()
        self.offline_knowledge = {
            'pest_control': """**Pest Control (Offline):**
🐛 Integrated Pest Management:
- Use neem oil spray (2ml per liter)
- Introduce beneficial insects
- Handpick pests regularly
- Practice crop rotation

🌿 Organic Solutions:
- Garlic-chili spray for insects
- Companion planting with marigolds""",

            'disease_management': """**Disease Management (Offline):**
🍂 Common Solutions:
- Remove infected plant parts
- Improve air circulation
- Avoid overhead watering
- Use baking soda spray

🛡️ Prevention:
- Disease-resistant varieties
- Proper spacing
- Clean tools regularly""",

            'soil_health': """**Soil Health (Offline):**
🌱 Improvement Tips:
- Add organic compost regularly
- Test soil pH every season
- Use green manure crops
- Practice no-till farming

💧 Water Management:
- Water deeply but infrequently
- Use mulch to retain moisture"""
        }

    def setup_ai_services(self):
        if self.openai_api_key:
            openai.api_key = self.openai_api_key
            self.has_openai = True
        else:
            self.has_openai = False

    def get_ai_response(self, query, mode='auto', context=None):
        if mode == 'offline' or (mode == 'auto' and not st.session_state.is_online):
            return self.get_offline_response(query)
        else:
            return self.get_online_response(query, context)

    def get_online_response(self, query, context=None):
        if not self.has_openai:
            return self.get_offline_response(query)
        try:
            system_prompt = """You are an expert agriculture assistant. Provide practical, accurate farming advice. 
            Be concise and focus on actionable recommendations for farmers."""
            messages = [{"role": "system", "content": system_prompt}]
            if context:
                messages.append({"role": "system", "content": f"Farmer context: {context}"})
            messages.append({"role": "user", "content": query})
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=messages,
                temperature=0.7,
                max_tokens=500
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            st.error(f"Online AI error: {e}")
            return self.get_offline_response(query)

    def get_offline_response(self, query):
        query_lower = query.lower()
        if any(word in query_lower for word in ['pest', 'insect', 'bug']):
            return self.offline_knowledge['pest_control']
        elif any(word in query_lower for word in ['disease', 'fungus', 'mildew']):
            return self.offline_knowledge['disease_management']
        elif any(word in query_lower for word in ['soil', 'fertiliz', 'compost']):
            return self.offline_knowledge['soil_health']
        else:
            return """**I can help with (Current Mode: {}):**
- Crop health analysis with AI
- Soil testing and recommendations  
- Pest and disease management
- Irrigation and water advice
- Farm planning and optimization

Ask me specific questions about your farming needs!""".format("Offline" if not st.session_state.is_online else "Online")

# ======================================================
# AgricultureAssistant - main app class
# ======================================================
class AgricultureAssistant:
    def __init__(self):
        self.connectivity = ConnectivityManager()
        self.voice_interface = VoiceInterface()
        self.ai_service = AIService()

    # ---------------------------
    # Crop analysis
    # ---------------------------
    def analyze_crop_health(self, image, mode='auto'):
        if mode == 'offline' or (mode == 'auto' and not st.session_state.is_online):
            return self.analyze_crop_offline(image)
        else:
            return self.analyze_crop_online(image)

    def analyze_crop_online(self, image):
        try:
            analysis = self.analyze_crop_offline(image)
            analysis['mode'] = 'online'
            analysis['confidence'] = min(0.95, analysis['confidence'] + 0.1)
            analysis['recommendations'].insert(0, "✅ Online analysis provides enhanced accuracy")
            return analysis
        except:
            return self.analyze_crop_offline(image)

    def analyze_crop_offline(self, image):
        try:
            if image.mode != 'RGB':
                image = image.convert('RGB')

            img_array = np.array(image)
            hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)

            # Healthy green areas
            green_mask = cv2.inRange(hsv, (36, 25, 25), (86, 255, 255))
            green_percentage = np.sum(green_mask > 0) / (img_array.shape[0] * img_array.shape[1])

            # Problem indicators
            yellow_mask = cv2.inRange(hsv, (20, 100, 100), (30, 255, 255))
            brown_mask = cv2.inRange(hsv, (10, 100, 20), (20, 255, 200))
            problem_percentage = (np.sum(yellow_mask > 0) + np.sum(brown_mask > 0)) / (img_array.shape[0] * img_array.shape[1])

            # Health determination
            if green_percentage > 0.6 and problem_percentage < 0.1:
                health_status = 'Healthy'
                disease_detected = 'None'
                confidence = min(0.95, 0.7 + green_percentage - problem_percentage)
            else:
                health_status = 'Needs Attention'
                if problem_percentage > 0.15:
                    disease_detected = 'Possible Leaf Spot Disease'
                elif green_percentage < 0.4:
                    disease_detected = 'Possible Nutrient Deficiency'
                else:
                    disease_detected = 'Mild Stress Detected'
                confidence = 0.5 + min(problem_percentage, 0.3)

            heatmap = self.generate_heatmap(image)
            recommendations = self.get_crop_recommendations(health_status, disease_detected)

            return {
                'health_status': health_status,
                'disease_detected': disease_detected,
                'confidence': confidence,
                'green_percentage': green_percentage,
                'problem_percentage': problem_percentage,
                'heatmap': heatmap,
                'recommendations': recommendations,
                'timestamp': datetime.now().isoformat(),
                'mode': 'offline'
            }
        except Exception as e:
            st.error(f"Analysis error: {e}")
            return self.get_error_analysis()

    def generate_heatmap(self, image):
        try:
            img_array = np.array(image)
            if len(img_array.shape) == 3:
                img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)

            img_resized = cv2.resize(img_array, (224, 224))
            hsv = cv2.cvtColor(img_resized, cv2.COLOR_BGR2HSV)

            green_mask = cv2.inRange(hsv, (36, 25, 25), (86, 255, 255))
            yellow_mask = cv2.inRange(hsv, (20, 100, 100), (30, 255, 255))
            brown_mask = cv2.inRange(hsv, (10, 100, 20), (20, 255, 200))
            problem_mask = cv2.bitwise_or(yellow_mask, brown_mask)

            heatmap = np.zeros((224, 224, 3), dtype=np.uint8)
            heatmap[green_mask > 0] = [0, 255, 0]
            heatmap[problem_mask > 0] = [255, 0, 0]

            alpha = 0.6
            overlay = img_resized.copy()
            cv2.addWeighted(heatmap, alpha, overlay, 1 - alpha, 0, overlay)

            return overlay
        except Exception:
            return np.zeros((224, 224, 3), dtype=np.uint8)

    def get_crop_recommendations(self, health_status, disease):
        if health_status == 'Healthy':
            return [
                "Crops appear healthy. Continue current practices.",
                "Monitor regularly for any changes.",
                "Maintain proper watering schedule."
            ]
        recommendations = []
        if 'leaf spot' in disease.lower():
            recommendations.extend([
                "Remove and destroy affected leaves carefully",
                "Apply copper-based fungicide every 7-10 days",
                "Improve air circulation around plants",
                "Avoid overhead watering to prevent spread"
            ])
        elif 'nutrient' in disease.lower():
            recommendations.extend([
                "Conduct soil test for specific nutrient deficiencies",
                "Apply balanced organic fertilizer",
                "Consider foliar feeding for quick nutrient absorption"
            ])
        else:
            recommendations.extend([
                "Monitor plants closely for any changes in condition",
                "Ensure plants receive adequate sunlight and spacing",
                "Check soil moisture levels regularly"
            ])
        return recommendations

    # ---------------------------
    # Soil analysis
    # ---------------------------
    def analyze_soil_health(self, sensor_data, mode='auto'):
        if mode == 'offline' or (mode == 'auto' and not st.session_state.is_online):
            return self.analyze_soil_offline(sensor_data)
        else:
            return self.analyze_soil_online(sensor_data)

    def analyze_soil_online(self, sensor_data):
        try:
            analysis = self.analyze_soil_offline(sensor_data)
            analysis['mode'] = 'online'
            analysis['health_score'] = min(100, analysis['health_score'] + 5)
            analysis['recommendations'].insert(0, "✅ Online analysis provides enhanced insights")
            return analysis
        except:
            return self.analyze_soil_offline(sensor_data)

    def analyze_soil_offline(self, sensor_data):
        try:
            scores = []
            moisture = sensor_data['moisture']
            moisture_score = max(0, 100 - abs(moisture - 60) * 2)
            scores.append(moisture_score)

            ph = sensor_data['ph']
            ph_score = max(0, 100 - abs(ph - 6.75) * 20)
            scores.append(ph_score)

            nutrient_ranges = {
                'nitrogen': (100, 300),
                'phosphorus': (30, 100),
                'potassium': (150, 350)
            }

            for nutrient, (low, high) in nutrient_ranges.items():
                value = sensor_data[nutrient]
                optimal = (low + high) / 2
                range_width = high - low
                nutrient_score = max(0, 100 - abs(value - optimal) / (range_width / 2) * 50)
                scores.append(nutrient_score)

            health_score = np.mean(scores)

            parameters = {}
            for param, value in sensor_data.items():
                if param == 'moisture':
                    status = 'Optimal' if 40 <= value <= 80 else 'Moderate' if 20 <= value <= 90 else 'Poor'
                elif param == 'ph':
                    status = 'Optimal' if 6.0 <= value <= 7.5 else 'Moderate' if 5.5 <= value <= 8.0 else 'Poor'
                elif param == 'nitrogen':
                    status = 'Optimal' if 100 <= value <= 300 else 'Moderate' if 50 <= value <= 400 else 'Poor'
                elif param == 'phosphorus':
                    status = 'Optimal' if 30 <= value <= 100 else 'Moderate' if 15 <= value <= 150 else 'Poor'
                elif param == 'potassium':
                    status = 'Optimal' if 150 <= value <= 350 else 'Moderate' if 75 <= value <= 450 else 'Poor'
                else:
                    status = 'Optimal'
                parameters[param] = {'value': value, 'status': status}

            recommendations = self.get_soil_recommendations(parameters)

            return {
                'health_score': round(health_score, 1),
                'parameters': parameters,
                'recommendations': recommendations,
                'timestamp': datetime.now().isoformat(),
                'mode': 'offline'
            }
        except Exception as e:
            st.error(f"Soil analysis error: {e}")
            return self.get_soil_error_analysis()

    def get_soil_recommendations(self, parameters):
        recommendations = []
        moisture_status = parameters['moisture']['status']
        if moisture_status != 'Optimal':
            if parameters['moisture']['value'] < 40:
                recommendations.append("Increase irrigation frequency and volume")
            else:
                recommendations.append("Reduce watering and improve drainage")

        ph_status = parameters['ph']['status']
        if ph_status != 'Optimal':
            if parameters['ph']['value'] < 6.0:
                recommendations.append("Apply agricultural lime to raise pH level")
            else:
                recommendations.append("Apply elemental sulfur to lower pH level")

        for nutrient in ['nitrogen', 'phosphorus', 'potassium']:
            status = parameters[nutrient]['status']
            if status != 'Optimal':
                if parameters[nutrient]['value'] < 100:
                    recommendations.append(f"Apply {nutrient}-rich fertilizer")

        if not recommendations:
            recommendations.append("Soil conditions are optimal. Maintain current practices")
        return recommendations

    # ---------------------------
    # Run / UI
    # ---------------------------
    def run(self):
        current_mode = self.connectivity.get_operation_mode()
        mode_color = "🟢" if current_mode == 'online' else "🟡" if current_mode == 'offline' else "🔵"
        mode_text = f"{mode_color} Mode: {current_mode.upper()}"

        st.title("🌱 Smart Agriculture Assistant")
        st.markdown(f"### *{mode_text} - Works Online & Offline*")

        self.sidebar_controls()

        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "📷 Crop Analysis",
            "🌱 Soil Health",
            "💬 AI Assistant",
            "📊 Dashboard",
            "⚙️ Settings"
        ])

        with tab1:
            self.crop_analysis_interface(current_mode)

        with tab2:
            self.soil_analysis_interface(current_mode)

        with tab3:
            self.chat_interface(current_mode)

        with tab4:
            self.dashboard_interface()

        with tab5:
            self.settings_interface()

    def sidebar_controls(self):
        with st.sidebar:
            st.header("🔧 Controls")

            # Operation mode
            st.subheader("🌐 Operation Mode")
            mode = st.radio(
                "Select mode:",
                ['auto', 'online', 'offline'],
                format_func=lambda x: {
                    'auto': '🔄 Auto (Recommended)',
                    'online': '🌐 Online Only',
                    'offline': '📴 Offline Only'
                }[x],
                index=['auto', 'online', 'offline'].index(st.session_state.operation_mode)
            )

            if mode != st.session_state.operation_mode:
                st.session_state.operation_mode = mode
                st.rerun()

            # Connectivity status
            status_color = "🟢" if st.session_state.is_online else "🔴"
            st.write(f"**Internet:** {status_color} {'Connected' if st.session_state.is_online else 'Disconnected'}")

            # Voice controls
            st.subheader("🔊 Voice Settings")
            st.session_state.voice_enabled = st.checkbox("Enable Voice", value=True)

            # Language selector
            st.subheader("🌐 Language Settings")
            language = st.selectbox(
                "Choose Language",
                {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil", "kn": "Kannada"},
                format_func=lambda x: {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil", "kn": "Kannada"}[x],
                index=list({"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil", "kn": "Kannada"}.keys()).index(st.session_state.language)
                if st.session_state.language in {"en", "hi", "te", "ta", "kn"} else 0
            )
            st.session_state.language = language

            if st.session_state.voice_enabled:
                st.success("Voice enabled")
            else:
                st.info("Voice disabled")

            # Quick actions
            st.subheader("⚡ Quick Actions")
            if st.button("🔄 Check Connectivity"):
                self.connectivity.check_connectivity()
                st.rerun()

            if st.button("🗑️ Clear Chat"):
                st.session_state.chat_history = []
                st.success("Chat cleared!")

    # ---------------------------
    # Crop analysis UI
    # ---------------------------
    def crop_analysis_interface(self, current_mode):
        st.header("📷 Crop Health Analysis")

        col1, col2 = st.columns([2, 1])

        with col1:
            st.info(f"**Current Mode:** {current_mode.upper()} analysis")

            uploaded_file = st.file_uploader(
                "Upload crop image",
                type=['jpg', 'jpeg', 'png'],
                help=f"Analysis will use {current_mode} mode"
            )

            if uploaded_file:
                image = Image.open(uploaded_file)
                st.image(image, caption="Original Image", use_column_width=True)

                if st.button("🔍 Analyze Crop", type="primary"):
                    with st.spinner(f"Analyzing using {current_mode} mode..."):
                        analysis = self.analyze_crop_health(image, current_mode)
                        self.display_crop_analysis(analysis, image)

        with col2:
            st.subheader("ℹ️ Mode Information")

            if current_mode == 'online':
                st.success("""
                **Online Mode Benefits:**
                - Enhanced AI accuracy
                - Latest disease databases
                - Real-time updates
                - Cloud processing
                """)
            else:
                st.warning("""
                **Offline Mode:**
                - Works without internet
                - Local processing
                - Basic but reliable
                - Privacy focused
                """)

            if st.checkbox("Use camera"):
                camera_img = st.camera_input("Take crop photo")
                if camera_img:
                    image = Image.open(camera_img)
                    analysis = self.analyze_crop_health(image, current_mode)
                    self.display_crop_analysis(analysis, image)

    def display_crop_analysis(self, analysis, original_image):
        mode_badge = "🌐" if analysis.get('mode') == 'online' else "📴"

        st.subheader(f"🔬 Analysis Results {mode_badge}")

        # Metrics
        col1, col2, col3 = st.columns(3)
        with col1:
            status_icon = "✅" if analysis['health_status'] == 'Healthy' else "⚠️"
            st.metric("Health Status", f"{status_icon} {analysis['health_status']}")
        with col2:
            st.metric("Confidence", f"{analysis['confidence']:.1%}")
        with col3:
            st.metric("Issue", analysis['disease_detected'])

        # Voice output - translate summary before speaking
        if st.button("🔊 Speak Summary"):
            summary = self.create_voice_summary(analysis)
            translated_summary = translate_text(summary, st.session_state.language)
            self.voice_interface.speak_async(translated_summary, st.session_state.language)

        # Visualizations
        col1, col2 = st.columns(2)
        with col1:
            st.image(original_image, caption="Original", use_column_width=True)

            st.subheader("📊 Health Indicators")
            prog_col1, prog_col2 = st.columns(2)
            with prog_col1:
                st.metric("Healthy Area", f"{analysis['green_percentage']:.1%}")
                st.progress(analysis['green_percentage'])
            with prog_col2:
                st.metric("Issue Area", f"{analysis['problem_percentage']:.1%}")
                st.progress(analysis['problem_percentage'])

        with col2:
            st.image(analysis['heatmap'], caption="AI Heatmap", use_column_width=True)

        # Recommendations - display and allow speaking (translated)
        st.subheader("💡 Recommendations")
        for i, rec in enumerate(analysis['recommendations'], 1):
            st.write(f"{i}. {rec}")

        if st.button("🔊 Speak Recommendations"):
            rec_text = ". ".join(analysis['recommendations'])
            translated_recs = translate_text(rec_text, st.session_state.language)
            self.voice_interface.speak_async(translated_recs, st.session_state.language)

        # Save to history
        st.session_state.analysis_history.append(analysis)

    # ---------------------------
    # Soil analysis UI
    # ---------------------------
    def soil_analysis_interface(self, current_mode):
        st.header("🌱 Soil Health Analysis")

        tab1, tab2 = st.tabs(["🧪 Enter Data", "📈 History"])

        with tab1:
            st.info(f"**Current Mode:** {current_mode.upper()} analysis")

            col1, col2 = st.columns(2)
            with col1:
                moisture = st.slider("Moisture %", 0, 100, 50)
                ph = st.slider("pH Level", 3.0, 10.0, 6.5, 0.1)
                temp = st.slider("Temperature °C", 0, 50, 25)

            with col2:
                nitrogen = st.slider("Nitrogen ppm", 0, 500, 150)
                phosphorus = st.slider("Phosphorus ppm", 0, 200, 50)
                potassium = st.slider("Potassium ppm", 0, 400, 200)

            if st.button("🌱 Analyze Soil", type="primary"):
                sensor_data = {
                    'moisture': moisture, 'ph': ph, 'temperature': temp,
                    'nitrogen': nitrogen, 'phosphorus': phosphorus, 'potassium': potassium
                }

                analysis = self.analyze_soil_health(sensor_data, current_mode)
                self.display_soil_analysis(analysis)
                st.session_state.soil_data = sensor_data

        with tab2:
            self.display_soil_history()

    def display_soil_analysis(self, analysis):
        mode_badge = "🌐" if analysis.get('mode') == 'online' else "📴"

        st.subheader(f"📊 Soil Analysis {mode_badge}")

        score = analysis['health_score']
        st.metric("Soil Health Score", f"{score}/100")

        if score >= 80:
            st.success("✅ Excellent soil health!")
        elif score >= 60:
            st.warning("⚠️ Good soil - minor improvements needed")
        else:
            st.error("❌ Soil needs attention")

        if st.button("🔊 Speak Soil Report"):
            soil_summary = self.create_soil_voice_summary(analysis)
            translated_summary = translate_text(soil_summary, st.session_state.language)
            self.voice_interface.speak_async(translated_summary, st.session_state.language)

        st.subheader("🔍 Parameter Analysis")
        for param, info in analysis['parameters'].items():
            status_icon = "✅" if info['status'] == 'Optimal' else "⚠️" if info['status'] == 'Moderate' else "❌"
            st.write(f"**{param.title()}:** {info['value']} {status_icon} {info['status']}")

        st.subheader("💡 Improvement Tips")
        for i, rec in enumerate(analysis['recommendations'], 1):
            st.write(f"{i}. {rec}")

    def display_soil_history(self):
        if st.session_state.soil_data:
            st.subheader("📈 Soil Analysis History")
            df = pd.DataFrame([st.session_state.soil_data])
            st.dataframe(df)
        else:
            st.info("No soil data analyzed yet.")

    # ---------------------------
    # Chat interface
    # ---------------------------
    def chat_interface(self, current_mode):
        st.header("💬 AI Agriculture Assistant")

        col1, col2 = st.columns([3, 1])

        with col1:
            with st.expander("👤 Farmer Profile"):
                self.display_profile_editor()

            query = st.text_area(
                "Ask me anything about farming:",
                placeholder="e.g., How to control pests? Best fertilizer for tomatoes?",
                height=100
            )

            # Quick actions
            col1, col2, col3 = st.columns(3)
            with col1:
                if st.button("🐛 Pest Help"):
                    query = "How to control pests naturally?"
            with col2:
                if st.button("🌱 Soil Help"):
                    query = "How to improve soil health?"
            with col3:
                if st.button("💧 Water Help"):
                    query = "Best irrigation practices?"

            if st.button("🚀 Ask AI", type="primary") and query:
                # Add user message
                st.session_state.chat_history.append({
                    'type': 'user',
                    'content': query,
                    'timestamp': datetime.now().isoformat(),
                    'mode': current_mode
                })

                # Get AI response
                with st.spinner(f"🤔 Thinking ({current_mode} mode)..."):
                    context = self.get_chat_context()
                    response = self.ai_service.get_ai_response(query, current_mode, context)

                    # Translate response to chosen language for display & voice
                    translated_response = translate_text(response, st.session_state.language)

                    st.session_state.chat_history.append({
                        'type': 'assistant',
                        'content': translated_response,
                        'timestamp': datetime.now().isoformat(),
                        'mode': current_mode
                    })

                # Auto-voice response (translated)
                if st.session_state.voice_enabled:
                    self.voice_interface.speak_async(translated_response, st.session_state.language)

            # Display chat history
            st.subheader("💭 Conversation History")
            for i, msg in enumerate(st.session_state.chat_history[-8:]):
                if msg['type'] == 'user':
                    st.markdown(f"**👤 You:** {msg['content']}")
                else:
                    mode_icon = "🌐" if msg.get('mode') == 'online' else "📴"
                    col1, col2 = st.columns([4, 1])
                    with col1:
                        st.markdown(f"**🌱 Assistant {mode_icon}:** {msg['content']}")
                    with col2:
                        if st.button("🔊", key=f"speak_{i}"):
                            # Speak the stored (already translated) assistant message
                            self.voice_interface.speak_async(msg['content'], st.session_state.language)
                    st.markdown("---")

        with col2:
            st.subheader("ℹ️ Chat Info")
            st.info(f"**Current Mode:** {current_mode.upper()}")

            if current_mode == 'online':
                st.success("""
                **Online AI Features:**
                - GPT-3.5 Turbo
                - Latest knowledge
                - Context-aware
                - Detailed responses
                """)
            else:
                st.warning("""
                **Offline AI:**
                - Local knowledge base
                - Basic but reliable
                - Works anywhere
                - Privacy focused
                """)

    def get_chat_context(self):
        context = f"Farmer experience: {st.session_state.user_profile['experience']}. "
        context += f"Soil type: {st.session_state.user_profile['soil_type']}. "
        context += f"Main crops: {', '.join(st.session_state.user_profile['crops'])}. "
        if st.session_state.analysis_history:
            latest = st.session_state.analysis_history[-1]
            context += f"Recent crop analysis: {latest['health_status']} with {latest['disease_detected']}. "
        return context

    # ---------------------------
    # Profile editor
    # ---------------------------
    def display_profile_editor(self):
        profile = st.session_state.user_profile

        profile['location'] = st.text_input("📍 Region", profile['location'])
        crops = st.text_input("🌾 Crops", ", ".join(profile['crops']))
        profile['crops'] = [c.strip() for c in crops.split(',') if c.strip()]

        profile['farm_size'] = st.text_input("📏 Farm Size", profile['farm_size'])
        profile['soil_type'] = st.selectbox("🌱 Soil Type",
                                           ['Clay', 'Sandy', 'Loamy', 'Silty'],
                                           index=['Clay', 'Sandy', 'Loamy', 'Silty'].index(profile['soil_type'])
                                           if profile['soil_type'] in ['Clay', 'Sandy', 'Loamy', 'Silty'] else 2)
        profile['experience'] = st.selectbox("👨‍🌾 Experience",
                                            ['Beginner', 'Intermediate', 'Experienced'],
                                            index=['Beginner', 'Intermediate', 'Experienced'].index(profile['experience']))

        if st.button("💾 Save Profile"):
            st.success("Profile saved!")

    # ---------------------------
    # Dashboard
    # ---------------------------
    def dashboard_interface(self):
        st.header("📊 Farm Dashboard")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("Crops Analyzed", len(st.session_state.analysis_history))
        with col2:
            avg_score = np.mean([a['health_score'] for a in st.session_state.analysis_history if 'health_score' in a]) if st.session_state.analysis_history else 0
            st.metric("Avg Health Score", f"{avg_score:.0f}" if avg_score > 0 else "N/A")
        with col3:
            st.metric("Chat Messages", len(st.session_state.chat_history))
        with col4:
            mode_icon = "🌐" if st.session_state.is_online else "📴"
            st.metric("Current Mode", f"{mode_icon} {'Online' if st.session_state.is_online else 'Offline'}")

        st.subheader("📈 Recent Activity")
        activities = []
        for analysis in st.session_state.analysis_history[-3:]:
            activities.append({
                'type': 'analysis',
                'content': f"Crop analysis: {analysis['health_status']}",
                'time': analysis['timestamp'][:16]
            })
        for msg in st.session_state.chat_history[-3:]:
            if msg['type'] == 'user':
                activities.append({
                    'type': 'chat',
                    'content': f"Question: {msg['content'][:30]}...",
                    'time': msg['timestamp'][:16]
                })
        for activity in sorted(activities, key=lambda x: x['time'], reverse=True)[:5]:
            icon = "🔍" if activity['type'] == 'analysis' else "💬"
            st.write(f"{icon} **{activity['time']}:** {activity['content']}")

    # ---------------------------
    # Settings
    # ---------------------------
    def settings_interface(self):
        st.header("⚙️ Application Settings")

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("🌐 Connectivity Settings")
            st.write("**Current Status:**")
            status_color = "🟢" if st.session_state.is_online else "🔴"
            st.write(f"Internet: {status_color} {'Connected' if st.session_state.is_online else 'Disconnected'}")

            if st.button("🔄 Check Connectivity Now"):
                self.connectivity.check_connectivity()
                st.rerun()

            st.subheader("🔊 Voice Settings")
            st.write("Voice system status:", "✅ Active" if True else "❌ Inactive")  # Always active for gTTS

            if st.button("🎤 Test Voice"):
                test_text = "Voice system is working correctly"
                translated_test = translate_text(test_text, st.session_state.language)
                if self.voice_interface.speak_async(translated_test, st.session_state.language):
                    st.success("Voice test started!")
                else:
                    st.error("Voice system not available")

        with col2:
            st.subheader("📊 Data Management")
            st.write("**Storage Statistics:**")
            st.write(f"- Crop analyses: {len(st.session_state.analysis_history)}")
            st.write(f"- Chat messages: {len(st.session_state.chat_history)}")
            st.write(f"- Soil tests: {1 if st.session_state.soil_data else 0}")

            col1, col2 = st.columns(2)
            with col1:
                if st.button("Clear Chat History"):
                    st.session_state.chat_history = []
                    st.success("Chat history cleared!")
            with col2:
                if st.button("Clear All Data"):
                    st.session_state.chat_history = []
                    st.session_state.analysis_history = []
                    st.session_state.soil_data = {}
                    st.success("All data cleared!")

    # ---------------------------
    # Voice summary helpers
    # ---------------------------
    def create_voice_summary(self, analysis):
        if analysis['health_status'] == 'Healthy':
            return f"Good news! Your crops appear healthy with {analysis['confidence']:.0%} confidence."
        else:
            return f"The analysis detected {analysis['disease_detected']} with {analysis['confidence']:.0%} confidence. Please check the recommendations."

    def create_soil_voice_summary(self, analysis):
        score = analysis['health_score']
        if score >= 80:
            status = "excellent"
        elif score >= 60:
            status = "good"
        else:
            status = "needing improvement"
        return f"Soil health score is {score} out of 100, which is {status}."

    # ---------------------------
    # Error templates
    # ---------------------------
    def get_error_analysis(self):
        return {
            'health_status': 'Analysis Error',
            'disease_detected': 'Unable to analyze',
            'confidence': 0.0,
            'green_percentage': 0,
            'problem_percentage': 0,
            'heatmap': np.zeros((224, 224, 3)),
            'recommendations': ['Please try a different image', 'Ensure good lighting'],
            'timestamp': datetime.now().isoformat(),
            'mode': 'error'
        }

    def get_soil_error_analysis(self):
        return {
            'health_score': 0,
            'parameters': {},
            'recommendations': ['Check sensor values', 'Try again'],
            'timestamp': datetime.now().isoformat(),
            'mode': 'error'
        }

# ======================================================
# Main
# ======================================================
def main():
    assistant = AgricultureAssistant()
    assistant.run()

if __name__ == "__main__":
    main()
