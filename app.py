import streamlit as st
import pandas as pd
import zipfile
import io
import os
import pypdf
import docx2txt
from typing import TypedDict, List
from dotenv import load_dotenv

# LangChain Imports
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate

# 1. Load Environment Variables
load_dotenv()

# Securely get API key from environment only
api_key = os.getenv("gemini")

# 2. Define the Structured Output Schema using TypedDict
class ResumeSchema(TypedDict):
    full_name: str
    email: str
    phone_number: str
    years_of_experience: str
    skills: List[str]
    summary: str
    linkedin_or_portfolio_links: List[str]

# 3. Streamlit Page Config
st.set_page_config(page_title="AI Resume Analyzer", layout="wide")

# --- CUSTOM SIDEBAR CONTENT ---
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/3815/3815949.png", width=60)
    st.title("🤖 AI Analyst")
    st.markdown("---")
    
    st.subheader("🚀 Features")
    st.markdown("""
    - **Bulk Processing:** Upload ZIP files.
    - **Smart Extraction:** Uses Gemini 2.5 Flash.
    - **Format Support:** PDF & DOCX.
    - **Export:** Auto-generates CSV reports.
    """)
    
    st.markdown("---")
    
    st.subheader("💡 How to Use")
    st.info(
        "1. Compress your resumes into a ZIP folder.\n"
        "2. Upload the ZIP file here.\n"
        "3. Click 'Analyze Resumes'.\n"
        "4. Download your structured data!"
    )
    
    st.markdown("---")
    st.caption(f"System Status: {'✅ Online' if api_key else '❌ API Key Missing'}")
    st.caption("Powered by LangChain & Google Gemini")

# Main Content
st.title("📄 AI-Powered Resume Analyzer & CSV Generator")
st.markdown("""
Welcome! This tool automates the process of reviewing resumes. 
Upload a bulk collection of documents, and our AI will extract the key details for you.
""")

# Check for API Key securely
if not api_key:
    st.error("⚠️ Google API Key is missing! Please check your `.env` file.")
    st.stop()

# 4. Initialize LangChain Components
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0,
    google_api_key=api_key,
    max_retries=2
)

# Bind the TypedDict to the model to enforce structure
structured_llm = llm.with_structured_output(ResumeSchema)

# Define the Prompt
prompt_template = ChatPromptTemplate.from_template(
    """
    You are an expert HR Recruitment Specialist.
    Analyze the following resume text and extract the information strictly matching the structure.
    
    If a field is not found, return "Not Found" or an empty list.
    
    RESUME TEXT:
    {text}
    """
)

# Create the Chain
chain = prompt_template | structured_llm

# 5. Helper Functions for File Processing
def extract_text_from_pdf(file_bytes):
    try:
        pdf_reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() or ""
        return text
    except Exception as e:
        return f"Error reading PDF: {e}"

def extract_text_from_docx(file_bytes):
    try:
        return docx2txt.process(io.BytesIO(file_bytes))
    except Exception as e:
        return f"Error reading DOCX: {e}"

# 6. Main Application Logic
uploaded_file = st.file_uploader("Upload Resumes (ZIP)", type="zip")

if uploaded_file is not None:
    if st.button("Analyze Resumes", type="primary"):
        results = []
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # Read the ZIP file
        with zipfile.ZipFile(uploaded_file, "r") as z:
            file_list = [f for f in z.namelist() if f.endswith(('.pdf', '.docx')) and not f.startswith('__MACOSX')]
            total_files = len(file_list)
            
            for i, filename in enumerate(file_list):
                status_text.text(f"Processing {i+1}/{total_files}: {filename}")
                
                # Extract Text
                with z.open(filename) as f:
                    file_bytes = f.read()
                    
                    if filename.endswith(".pdf"):
                        text = extract_text_from_pdf(file_bytes)
                    elif filename.endswith(".docx"):
                        text = extract_text_from_docx(file_bytes)
                    else:
                        text = ""
                
                # Process with AI if text was extracted
                if text and len(text) > 50:
                    try:
                        response = chain.invoke({"text": text})
                        data = dict(response)
                        data['filename'] = filename
                        results.append(data)
                    except Exception as e:
                        st.error(f"Failed to analyze {filename}: {e}")
                
                # Update progress
                progress_bar.progress((i + 1) / total_files)

        status_text.success("Processing Complete!")
        
        # 7. Display and Download Results
        if results:
            df = pd.DataFrame(results)
            
            # Reorder columns to put filename first
            cols = ['filename'] + [c for c in df.columns if c != 'filename']
            df = df[cols]
            
            st.success(f"Successfully analyzed {len(results)} resumes.")
            
            # Interactive Table
            st.dataframe(df, use_container_width=True)
            
            # CSV Download
            csv = df.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Download CSV Report",
                data=csv,
                file_name="resume_analysis.csv",
                mime="text/csv",
                type="primary"
            )
        else:
            st.warning("No valid resumes found or processed.")