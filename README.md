# plant_disease_detection

🌱 Smart Agriculture Assistant

An AI-powered hybrid agriculture assistant that helps farmers and agronomists diagnose plant diseases, assess soil health, and receive intelligent farming advice — all while functioning both online and offline.

🚀 Features

Hybrid AI Operation:
Works offline using lightweight on-device models and switches to online mode for advanced analysis.

Crop Health Detection:
Analyze crop images for diseases, nutrient deficiencies, and stress using HSV-based image processing and AI models.

Soil Health Analysis:
Enter sensor data (moisture, pH, NPK) to receive a detailed soil health report and actionable recommendations.

AI Chat Assistant:
Ask farming-related questions and get instant answers using OpenAI (online) or an offline knowledge base.

Voice Support & Translation:
Multilingual support with text-to-speech (gTTS) and translation via Deep Translator, making it accessible for local farmers.

Dashboard & History Tracking:
Review past analyses, track soil data, and monitor AI interactions over time.

🧠 Tech Stack
Layer	Technology
Frontend	Streamlit
Backend / AI Logic	Python (OpenCV, NumPy, TensorFlow, Torch)
Cloud Integration	OpenAI API (for online AI responses)
Translation & Voice	Deep Translator, gTTS
Data Handling	Pandas, SQLite / Session State
Visualization	Matplotlib
⚙️ Installation
1️⃣ Clone the repository
git clone https://github.com/<your-username>/smart-agriculture-assistant.git
cd smart-agriculture-assistant

2️⃣ Install dependencies
pip install -r requirements.txt

3️⃣ Set your OpenAI API key (optional for online mode)
export OPENAI_API_KEY="your_api_key_here"

4️⃣ Run the Streamlit app
streamlit run app.py

📸 Usage

Upload or capture a plant image in the “Crop Analysis” tab.

View AI-detected diseases, confidence scores, and recommendations.

Use the Soil Health tab to analyze soil data.

Chat with the AI Assistant for farming tips and management advice.

Check the Dashboard for your farm’s overall performance metrics.

🌐 Modes of Operation

Auto Mode: Automatically switches between online and offline.

Online Mode: Uses OpenAI + cloud AI for high accuracy.

Offline Mode: Relies on local image and rule-based analysis.

🔮 Future Enhancements

Integration of deep CNN models (YOLO, EfficientNet) for leaf disease localization.

Predictive analytics using weather and soil data.

Treatment marketplace and expert advisory system.

Drone and IoT integration for real-time field monitoring.
