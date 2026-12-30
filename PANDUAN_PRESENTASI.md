# Panduan demo BloopAI untuk kelompok

Gunakan panduan ini untuk mempelajari kode, menjalankan aplikasi, dan menjelaskan hasil pengujian secara jujur. Sesuaikan dengan ketentuan penggunaan AI pada mata kuliah.

## Pembagian materi

| Materi | Modul yang perlu dipahami |
|---|---|
| Desain antarmuka, tema, profil dan percakapan | app.py, src/ui.py, src/chat_history.py, assets/styles.css |
| Empat karakter, kedalaman jawaban dan Gemini | src/config.py, src/friends.py, src/rag_engine.py |
| Pemrosesan dokumen, indeks dan sumber | src/loaders.py, src/text_processing.py, src/vector_store.py, src/auto_indexer.py |
| Perhitungan, lampiran gambar dan pengujian | src/calculator.py, src/images.py, tests/ |

## Urutan demo

1. Jalankan run_bloopai.bat. Pilih Daftar atau Masuk. Perlihatkan sapaan sesuai tanggal dan nama akun serta GIF keempat maskot.
2. Buka panel kiri, ganti tema gelap ke terang dan pilih maskot berbeda melalui Berpikir. Perlihatkan warna aksennya.
3. Ketik “Aku sedang galau dan ingin cerita, jangan kasih solusi dulu.” Dengan pilihan Otomatis, SHINI diutamakan. NINI, ARIN, dan AMI juga dapat diajak curhat.
4. Pilih Berempat dan minta masing-masing memberi satu sudut pandang tentang cara belajar yang efektif. Respons berbeda berasal dari satu permintaan Gemini dengan format terstruktur.
5. Ketik “Harga Rp250.000 diskon 20%, berapa harga akhirnya?” Buka Hasil kalkulator. Potongan Rp50.000 dan harga akhir Rp200.000.
6. Unggah PDF pedoman akademik yang benar-benar digunakan kelompok. Aktifkan Mode uji akademik · PDF saja, lalu pilih PDF pedoman yang asli. Tanyakan isi file dan buka sumber jawabannya. Tanyakan topik di luar file dan evaluasi penolakan atau keterbatasannya.
7. Matikan mode uji akademik. Unggah screenshot yang tidak berisi informasi pribadi, lalu minta BloopAI menjelaskan gambar.
8. Tanyakan informasi terkini dengan pencarian internet aktif, lalu buka tautan sumber yang dikembalikan API.
9. Sematkan obrolan dan ubah nama profil. Keluar dan masuk lagi untuk memeriksa penyimpanan lokal. Coba akun kedua dan pastikan tugas, chat, serta sumber akun pertama tidak muncul.

## Pertanyaan yang dapat muncul

- Kenapa ada kalkulator Python? Model bahasa dapat salah menghitung. Untuk pola yang dikenali, aplikasi menghitung hasilnya sendiri dengan operasi rasional eksak.
- Kenapa memakai FAISS? Untuk menemukan potongan dokumen yang maknanya dekat dengan pertanyaan pengguna.
- Apa fungsi embedding? Mengubah teks menjadi vektor numerik menggunakan model multilingual E5. Vektor yang dinormalisasi dapat dibandingkan dengan inner product sebagai cosine similarity.
- Apakah upload melatih ulang Gemini? Tidak. Dokumen disimpan lokal, disiapkan menjadi vektor, dan kutipan yang relevan dikirim sebagai konteks pertanyaan.
- Apa bedanya mode dan persona? Mode memengaruhi tingkat penalaran dan anggaran token. Persona menentukan siapa yang berbicara dan gaya komunikasinya.
- Bagaimana agar situs dan file tidak dipelajari berulang kali? Manifest mencatat fingerprint, daftar sumber, metadata, dan indeks. Saat sumber berubah, vektor sumber lain dapat digunakan kembali.
- Apakah hasil selalu benar? Tidak ada jaminan untuk semua pertanyaan AI. Hasil kalkulator memiliki cakupan pola; jawaban umum, gambar, dan sumber harus diperiksa.
- Apa batasan privasi? Aplikasi lokal satu pengguna; profil belum autentikasi. API key disimpan di sesi atau .env, sedangkan riwayat di disk. Konteks yang dibutuhkan dikirim ke Gemini.

## Catatan hasil pengujian

Uji lokal mencakup kalkulator, pemilihan teman, format respons Gemini dengan mock, validasi gambar, URL, pemotongan teks, pembuatan indeks FAISS dengan E5, penggunaan ulang vektor setelah perubahan sumber, dan kontrol UI Streamlit. Uji API Gemini langsung, grounding web langsung, suara browser, dan instalasi Windows harus dilakukan dengan lingkungan dan key kelompok sendiri. Catat hasil yang benar-benar diamati pada demo.
