import streamlit as st
import os
import zipfile
import subprocess
import shutil
import json
import google.generativeai as genai

# ==========================================
# KONFIGURASI
# ==========================================
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "MASUKIN_API_KEY_LU_DISINI")
if GEMINI_API_KEY == "MASUKIN_API_KEY_LU_DISINI":
    st.error("API Key Gemini belum diatur! Silakan isi di menu Secrets Streamlit.")
    st.stop()

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

st.set_page_config(page_title="Roblox Shorts AI", page_icon="🎬", layout="wide")
st.title("🎬 Roblox Shorts AI (Auto-Resume)")
st.write("Bikin video 20+ detik tanpa takut timeout. Kalau macet, tinggal klik 'Lanjutkan'.")

WORK_DIR = "temp_project"
OUT_DIR = "temp_output"

# ==========================================
# FUNGSI PROSES
# ==========================================
def check_existing_parts():
    """Ngecek part mana aja yang udah selesai di-render"""
    done_parts = []
    for i in [1, 2, 3]:
        if os.path.exists(os.path.join(OUT_DIR, f"part{i}.mp4")):
            done_parts.append(i)
    return done_parts

def prepare_project(uploaded_file, ide_cerita):
    for d in [WORK_DIR, OUT_DIR]:
        if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(WORK_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)

    zip_path = "temp_upload.zip"
    with open(zip_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(WORK_DIR)

    prompt = f"""
    Kamu adalah Sutradara Animasi. Baca cerita ini:
    ---
    {ide_cerita}
    ---
    Bagi cerita ini menjadi TEPAT 3 bagian (Part 1, Part 2, Part 3) agar total durasi mencapai 20-25 detik.
    Output HANYA JSON Array berisi 3 objek:
    [
      {{"part": 1, "timeline": [{{"duration": 3.0, "action": "walk", "cam": "wide", "text": "..."}}]}},
      {{"part": 2, "timeline": [{{"duration": 3.0, "action": "idle", "cam": "close", "text": "..."}}]}},
      {{"part": 3, "timeline": [{{"duration": 4.0, "action": "run", "cam": "handheld", "text": "..."}}]}}
    ]
    """
    try:
        response = model.generate_content(prompt)
        json_text = response.text.replace("```json", "").replace("```", "").strip()
        data = json.loads(json_text)
        
        for item in data:
            with open(os.path.join(WORK_DIR, f"timeline_part{item['part']}.json"), "w") as f:
                json.dump(item['timeline'], f)
        return True
    except Exception as e:
        st.error(f"AI Error: {e}")
        return False

def render_part(part_num):
    render_script = None
    for root, dirs, files in os.walk(WORK_DIR):
        if "modal_render.py" in files:
            render_script = os.path.join(root, "modal_render.py")
            break
            
    if not render_script:
        st.error("modal_render.py tidak ditemukan di dalam Zip!")
        return False

    try:
        # Panggil script render lu dengan argumen part (misal: python modal_render.py 1)
        result = subprocess.run(["python", render_script, str(part_num)], capture_output=True, text=True)
        
        if result.returncode != 0:
            st.error(f"Error Part {part_num}: {result.stderr}")
            return False
            
        # Cari file mp4 hasil part ini
        found = False
        for root, dirs, files in os.walk(WORK_DIR):
            for file in files:
                if file.endswith(f"_part{part_num}.mp4") or (file.endswith(".mp4") and f"part{part_num}" in file):
                    src = os.path.join(root, file)
                    dst = os.path.join(OUT_DIR, f"part{part_num}.mp4")
                    shutil.copy(src, dst)
                    found = True
                    break
            if found: break
                    
        if not found:
            st.warning(f"Video Part {part_num} nggak ketemu. Pastikan modal_render.py menyimpan nama file dengan format '_part{part_num}.mp4'")
        return found
    except Exception as e:
        st.error(f"Gagal render: {e}")
        return False

# ==========================================
# UI STREAMLIT (TAMPILAN)
# ==========================================
tab1, tab2 = st.tabs(["🚀 Bikin Proyek Baru", "▶️ Lanjutkan Render"])

with tab1:
    st.header("Setup Awal")
    uploaded_file = st.file_uploader("Upload Zip Aset", type=["zip"])
    ide_cerita = st.text_area("Ide Cerita (20+ detik)", height=150)
    
    if st.button("Siapkan Proyek & AI"):
        if uploaded_file and ide_cerita:
            with st.spinner("AI menganalisa cerita..."):
                if prepare_project(uploaded_file, ide_cerita):
                    st.success("Proyek siap! Lanjut ke tab 'Lanjutkan Render'.")
        else:
            st.warning("Isi Zip dan cerita dulu!")

with tab2:
    st.header("Proses Render Otomatis")
    
    done = check_existing_parts()
    if done:
        st.info(f"✅ Part yang sudah selesai: {', '.join(map(str, done))}")
    else:
        st.info("Belum ada part yang selesai dirender.")
        
    st.write("Klik tombol di bawah. Sistem bakal nge-render part yang belum selesai aja.")

    if st.button("🎬 Mulai / Lanjutkan Render"):
        for i in [1, 2, 3]:
            if not os.path.exists(os.path.join(OUT_DIR, f"part{i}.mp4")):
                st.warning(f"Merender Part {i}... (Tinggalin aja, nanti balik lagi)")
                success = render_part(i)
                if success:
                    st.success(f"Part {i} Selesai! Lanjut ke part berikutnya...")
                else:
                    st.error(f"Gagal di Part {i}. Klik tombol lagi buat coba lanjutin.")
                    break
            else:
                st.text(f"Part {i} udah ada, di-skip...")

        # Cek apakah semua udah beres
        final_done = check_existing_parts()
        if len(final_done) == 3:
            st.success("Semua part selesai! Menggabungkan video...")
            concat_file = os.path.join(OUT_DIR, "list.txt")
            with open(concat_file, "w") as f:
                for i in [1, 2, 3]:
                    part_path = os.path.join(OUT_DIR, f"part{i}.mp4")
                    f.write(f"file '{part_path}'\n")
            
            final_out = os.path.join(OUT_DIR, "final_video.mp4")
            subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_file, "-c", "copy", final_out], capture_output=True)
            
            if os.path.exists(final_out):
                st.balloons()
                st.video(final_out)
                with open(final_out, "rb") as f:
                    st.download_button("📥 Download MP4 20 Detik", f, file_name="roblox_20s.mp4", mime="video/mp4")
