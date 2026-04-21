import streamlit as st
import google.generativeai as genai
import json
import os
from dotenv import load_dotenv
from fpdf import FPDF
from streamlit_mic_recorder import mic_recorder

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("🚨 Error crítico: No se encontró la GEMINI_API_KEY en el archivo .env")
    st.stop() # Detiene la app si no hay llave

genai.configure(api_key=api_key)

# --- CONFIGURACIÓN DE GEMINI ---
SYSTEM_PROMPT = """
Actúa como un examinador oficial certificado por el MCER (CEFR). 
Tu tarea es evaluar el nivel de inglés profesional de un empleado de una empresa global.
Evalúa basándote en: 1. Fluidez, 2. Riqueza de vocabulario, 3. Precisión gramatical.
No utilices tecnicismos de ingeniería; enfócate en la comunicación efectiva en el trabajo.
Devuelve un objeto JSON con esta estructura:
{
  "overall_level": "A1-C1",
  "breakdown": {"speaking": "B2", "writing": "B1", "reading": "C1", "listening": "B2"},
  "justification": "Explanation...",
  "improvement_tips": ["tip1", "tip2"]
}
"""

def evaluate_exam(inputs):
    model = genai.GenerativeModel(
        model_name="gemini-2.5-flash", # <--- CAMBIA A ESTO
        generation_config={"response_mime_type": "application/json"},
        system_instruction=SYSTEM_PROMPT
    )
    
    response = model.generate_content(inputs)
    
    # Imprimir en consola la respuesta cruda para depuración
    print("🤖 Respuesta cruda de Gemini:", response.text)
    
    if not response.text:
        return None
        
    return json.loads(response.text)

# --- INTERFAZ STREAMLIT ---
st.set_page_config(page_title="Globant English Certifier", page_icon="🌎")
st.title("🌎 Talent Passport: English Certification")

with st.sidebar:
    api_key = st.text_input("Ingresa tu Gemini API Key:", type="password")
    if api_key:
        genai.configure(api_key=api_key)

# CORRECCIÓN 1: Definir los nombres de las pestañas
tab1, tab2, tab3 = st.tabs(["Sección Escrita", "Sección Oral", "Resultados"])

with tab1:
    st.header("Sección Escrita")
    st.info("Task: Read and summarize this email.")
    writing_ans = st.text_area("Your response:")

with tab2:
    st.header("Sección Oral")
    st.write("Question: How do you manage a busy day at work?")
    # Agregué un 'key' para evitar conflictos en el estado de Streamlit
    audio = mic_recorder(start_prompt="⏺️ Record", stop_prompt="⏹️ Stop", key="recorder")
    if audio:
        st.audio(audio['bytes'])

with tab3:
    if st.button("Generate My Certificate"):
        if not writing_ans and not audio:
            st.warning("Completa al menos una sección (oral o escrita) para evaluar.")
        else:
            with st.spinner("IA is analyzing your skills..."):
                try:
                    content_to_send = [
                        f"Please evaluate the following inputs. Written response: {writing_ans}\n\nAttached Audio:"
                    ]
                    
                    if audio:
                        with open("temp.wav", "wb") as f:
                            f.write(audio['bytes'])
                        audio_file = genai.upload_file("temp.wav")
                        content_to_send.append(audio_file)
                    
                    # Llamar al modelo
                    result = evaluate_exam(content_to_send)
                    
                    # VALIDACIÓN DE SEGURIDAD
                    if result is None:
                        st.error("❌ Error: Gemini no pudo evaluar la respuesta o devolvió un formato inválido. Intenta escribir una respuesta más larga.")
                    else:
                        st.success(f"Verified Level: {result.get('overall_level', 'N/A')}")
                        
                        # Lógica de generación de PDF con FPDF
                        pdf = FPDF()
                        pdf.add_page()
                        pdf.set_font("Arial", style='B', size=16)
                        pdf.cell(200, 10, txt="Globant English Certification", ln=True, align='C')
                        pdf.ln(10)
                        
                        pdf.set_font("Arial", size=12)
                        pdf.cell(200, 10, txt=f"Overall Level: {result.get('overall_level', 'N/A')}", ln=True)
                        
                        pdf.set_font("Arial", style='B', size=12)
                        pdf.cell(200, 10, txt="Breakdown:", ln=True)
                        pdf.set_font("Arial", size=12)
                        
                        # Usar .get para evitar errores si falta alguna llave
                        breakdown = result.get('breakdown', {})
                        for skill, lvl in breakdown.items():
                            pdf.cell(200, 8, txt=f"- {skill.capitalize()}: {lvl}", ln=True)
                            
                        pdf.ln(5)
                        pdf.set_font("Arial", style='B', size=12)
                        pdf.cell(200, 10, txt="Justification:", ln=True)
                        pdf.set_font("Arial", size=12)
                        pdf.multi_cell(0, 8, txt=result.get('justification', 'No explanation provided.'))
                        
                        pdf.ln(5)
                        pdf.set_font("Arial", style='B', size=12)
                        pdf.cell(200, 10, txt="Improvement Tips:", ln=True)
                        pdf.set_font("Arial", size=12)
                        
                        tips = result.get('improvement_tips', [])
                        for tip in tips:
                            pdf.multi_cell(0, 8, txt=f"* {tip}")
                        
                        # Guardar y crear botón de descarga
                        pdf.output("certificate.pdf")
                        with open("certificate.pdf", "rb") as pdf_file:
                            st.download_button(
                                label="📥 Download Official Certificate",
                                data=pdf_file,
                                file_name="Globant_English_Certificate.pdf",
                                mime="application/pdf"
                            )
                        
                except Exception as e:
                    st.error(f"Hubo un error en el procesamiento: {e}")