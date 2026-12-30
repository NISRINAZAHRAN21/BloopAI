# BloopAI & Friends v6

[Buka BloopAI versi web](https://bloopai-friends.charminghaven33.chatgpt.site)

## Pilih tempat menggunakan BloopAI

| Versi | Akun dan data | Fitur |
|---|---|---|
| Web publik | Pengunjung bisa mencoba mode tamu. Gunakan **Masuk** dengan ChatGPT untuk menyimpan nama, tugas, dan obrolan. | GIF, sapaan berdasarkan tanggal, kartu ucapan, hitungan sederhana, obrolan dasar, dan daftar tugas. Jawaban AI bebas dan analisis lampiran memerlukan aktivasi Gemini di server. |
| Python di ZIP ini | Jalankan aplikasi, pilih **Daftar**, isi nama sapaan, nama pengguna, dan kata sandi minimal 15 karakter. Setelah itu, gunakan **Masuk** pada instalasi yang sama. | Keempat maskot, daftar tugas, kalkulator, dokumen, mode uji akademik, dan integrasi Gemini. |

Akun dan riwayat kedua versi terpisah. Di web, gunakan **Pengaturan → Nama sapaan** jika nama akunmu berbeda dari nama yang kamu inginkan. Obrolan tamu hanya ada di tab yang sedang terbuka. Di aplikasi lokal, buka panel kiri untuk mengubah profil, tema, mode uji akademik, dan sumber atau untuk keluar. Setelah masuk, aplikasi membuka halaman sapaan. Pilih riwayat untuk melanjutkan obrolan.

### Kalender sapaan

Sapaan mengikuti WIB. Aplikasi mendahulukan hari raya, lalu cuti bersama dan libur semester. Pada hari biasa, BloopAI menyapa dengan “Selamat datang”. Berkas `assets/kalender.json` berisi sumber dan tanggal. Hari libur nasional berdasarkan [SKB 2026](https://setneg.go.id/baca/index/inilah_skb_3_menteri_libur_nasional_dan_cuti_bersama_2026) dan [SKB 2027](https://setneg.go.id/baca/index/inilah_skb_3_menteri_libur_nasional_dan_cuti_bersama_2027). Libur semester mengikuti [kalender pendidikan DKI Jakarta 2026/2027](https://edu.jakarta.go.id/cdn/files/photos/cms/safe_1782283147614067495_2026-06-24_13%3A39%3A06_3a0f329e_pdf_001.pdf#page=15). Sekolah dan daerah lain dapat berbeda.

Untuk tahun yang belum terdaftar, aplikasi mencoba membaca [data kalender komunitas](https://github.com/guangrei/APIHariLibur_V2) tanpa mengirim identitas pengguna. Jika sumber tersebut tidak tersedia, tanggal tetap seperti Natal dan Tahun Baru tetap bekerja. Tanggal yang tidak diketahui menggunakan sapaan biasa. Saat pemerintah menerbitkan jadwal baru atau mengubah tanggal hari raya, perbarui data kalender di masing-masing versi. Periode libur semester perlu diperbarui mengikuti kalender pendidikan baru.

### Data lokal

Instalasi lokal menyimpan akun di `storage/accounts.sqlite3` dan berkas masing-masing akun di `storage/users/<id>/`. Kata sandi disimpan sebagai hash Argon2id. Jika memperbarui dari v5, ekstrak ke folder baru dan simpan folder lama sebagai cadangan. Riwayat dan dokumen bersama dari v5 tidak otomatis dipindahkan ke akun baru. Jangan membagikan folder `storage` atau berkas `.env`. Fitur pemulihan kata sandi lokal belum tersedia.

## 1. Empat teman

| Maskot | Mode Berpikir | Kepribadian dan minat |
|---|---|---|
| SHINI (mint, bulan) | Hemat | Si Penyayang. Mendengarkan curhat dan perasaan. |
| ARIN (biru, headphone) | Biasa | Si Ceria. Obrolan santai, humor, hiburan. |
| NINI (ungu, kacamata) | Tinggi | Si Pemikir. Bijak, reflektif, olahraga dan game. |
| AMI (merah pastel, mahkota) | Sangat Tinggi | Si Problem Solver. Coding, teknologi, dan solusi. |

Semua teman dapat mendengarkan, memberi sudut pandang bijak, dan membantu topik lain. Pemilih **Berpikir** mengatur tingkat pemrosesan, sedangkan pemilih **Teman yang menjawab** mengatur siapa yang berbicara. Keduanya independen. Pilih Otomatis, Berempat, atau satu nama. Kata “semuanya” atau permintaan eksplisit kepada beberapa karakter juga dipahami. Satu panggilan Gemini menghasilkan pesan dengan nama pembicara masing-masing, bukan empat panggilan API. Karakter adalah persona AI yang ditampilkan untuk memudahkan interaksi.

Contoh percakapan:
- Aku galau dan cuma ingin didengar.
- Nini, strategi apa yang bagus untuk pertandingan ini?
- Ami, bantu cari bug pada kode Python ini.
- Menurut kalian semua, bagaimana aku sebaiknya menyusun jadwal?
- Lanjutkan cerita sebelumnya dengan tokoh yang sama.

## 2. Instalasi Windows (Python 3.11 64-bit)

1. Ekstrak ZIP. Buka **folder BloopAI** di VS Code.
2. Instal Python 3.11 64-bit dan pastikan perintah `py -3.11` tersedia.
3. Klik ganda `setup_windows.bat` untuk menyiapkan virtual environment dan dependensi. Alternatif manual di PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Langkah menginstal PyTorch CPU lebih dahulu agar tidak mengunduh build GPU yang tidak dibutuhkan. Jika sudah memiliki file .env, jangan menimpanya.

4. Buat API key di [Google AI Studio](https://aistudio.google.com/apikey). Buka `.env` dan isi:

```dotenv
GEMINI_API_KEY=isi_key_milikmu
GEMINI_MODEL=gemini-helium
```

Jika tidak mau menyimpan key di file, isi melalui Pengaturan Admin setiap sesi. Jangan unggah key ke GitHub atau sisipkan ke screenshot tugas. Perhatikan batas kuota dan biaya akun.

5. Opsional untuk menguji indeks contoh terpisah. Perintah ini mengunduh model embedding saat pertama kali digunakan. Untuk mempelajari dokumen milikmu, unggah setelah masuk ke akun.

```powershell
.\.venv\Scripts\python.exe prebuild_index.py
```

6. Jalankan:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Atau klik ganda run_bloopai.bat. Buka alamat lokal yang ditampilkan, biasanya http://127.0.0.1:8501. Tidak perlu mengubah execution policy PowerShell karena perintah langsung memakai Python dalam virtual environment.

## 3. Cara menggunakan

- Pilih tema Terang, Gelap atau Kontras Tinggi. Aksen mengikuti maskot yang aktif di Berpikir.
- Pilih Berpikir dekat kolom pesan. SHINI menghemat kata dan token, AMI memakai kedalaman terbesar. Pilih teman yang menjawab di sebelahnya.
- Untuk ukuran huruf serta bahasa sederhana, buka Panduan & tampilan.
- Ketik pesan atau gunakan tombol + untuk melampirkan gambar PNG/JPG/WEBP dan dokumen.
- Pilih Bacakan/Stop untuk membaca jawaban dengan Web Speech API `id-ID`. Ketersediaan suara Indonesia bergantung pada browser dan sistem operasi.
- Riwayat obrolan dapat dicari, disematkan, diganti judul, dan dihapus. Profil lokal berada di bagian bawah sidebar. Penghapusan seluruh riwayat juga menghapus gambar percakapan lokal.

## 4. Basis pengetahuan

Setelah masuk, buka **Pengaturan Admin** di panel kiri. Kamu bisa memasukkan PDF, DOCX, TXT, Markdown, CSV, dan URL satu halaman per alamat. Klik **Pelajari ulang** untuk menyegarkan isi situs yang sudah tersimpan. Hanya unggah dokumen yang boleh kamu proses lewat layanan AI.

Indeks memakai `intfloat/multilingual-e5-small` dan FAISS IndexFlatIP. E5 menggunakan awalan query/passage dan normalisasi vektor. PDF diekstrak per halaman (header/footer berulang dan nomor halaman dibersihkan secara konservatif). Teks dipecah per halaman menjadi potongan sekitar 500 kata dengan overlap 50 sesuai laporan. Potongan panjang di-embedding melalui beberapa jendela token E5, lalu rata-rata vektor dinormalisasi menjadi satu vektor per potongan agar bagian akhir teks tidak terabaikan. Manifest menyimpan fingerprint file, daftar URL, metadata potongan, serta lokasi indeks. Sumber tak berubah menggunakan vektor lama bila sumber lain ditambah atau dihapus. Index tidak dimuat di halaman kosong. Hasil retrieval difilter dengan ambang relevansi awal 0,80 (dapat dievaluasi kembali menggunakan dokumen tugas); Gemini tetap perlu memeriksa apakah bukti benar-benar mendukung jawaban. Lampiran dokumen eksplisit diprioritaskan dalam konteks hingga 12 potongan.

Mode hybrid menggabungkan informasi lokal dengan kemampuan pengetahuan umum Gemini. Mode uji akademik membatasi pencarian dan jawaban pada PDF pedoman yang dipilih pengguna. Jawaban ditolak jika tidak menemukan bukti yang cukup; pencarian web, gambar dan pengetahuan umum dinonaktifkan. Mode ini membantu pengujian laporan, tetapi hasil AI tetap perlu diverifikasi.

BloopAI mengambil teks dengan Google Gemini API. Pencarian internet Otomatis mengizinkan Google Search pada pertanyaan faktual dan pengetahuan umum (misalnya ikan bernapas dengan apa), bukan hanya informasi terbaru. Jika istilah atau topik publik tidak dikenali sebagai pertanyaan faktual oleh aturan awal, Gemini dapat menandai kebutuhan verifikasi. Aplikasi lalu melakukan satu permintaan tambahan dengan Google Search otomatis. Jika tidak berhasil, BloopAI mengakui keterbatasannya. Logika pencarian memprioritaskan dokumen lokal sebelum mencari web. Dalam mode Otomatis, curhat, cerita kreatif, kalkulator, gambar, lampiran dokumen, serta pola data pribadi yang dikenali tidak memicu pencarian. Pendeteksian ini heuristik; matikan pencarian jika diperlukan. Pilihan Selalu/Mati juga tersedia. Sumber web berasal dari anotasi Gemini. Jika web tidak mengembalikan sumber atau tidak tersedia karena konfigurasi/kuota, UI memberi tahu pengguna. Bila diperlukan, aplikasi mencoba jawaban Gemini tanpa web. Saran pencarian dan kutipan web tampil di sesi aktif; tautannya tidak disimpan ke indeks atau riwayat permanen. Hasil grounding tidak dipakai untuk pelatihan atau pengumpulan URL otomatis. Teks jawaban grounding tersimpan hanya sebagai riwayat pengguna selama maksimum 729 hari.

## 5. Matematika

Kalkulator lokal memakai Decimal untuk membaca angka dan Fraction untuk operasi eksak. AST dibatasi ke angka, operator aritmetika, tanda kurung, dan pangkat terbatas; tidak menjalankan eval bebas. Pola yang didukung:
- Operasi aritmetika eksplisit, mis. (125*4)+10.
- Persen dari nilai, diskon/pajak, perubahan persentase.
- Konversi panjang, massa, waktu, volume yang tersedia.
- Bunga sederhana (tarif tahunan), mean dan median.

Contoh `Harga Rp250.000 diskon 20%` menghasilkan 200000. Angka dengan titik tiga digit dipahami sebagai pemisah ribuan Indonesia. Gunakan koma untuk desimal, mis. 0,125. Untuk daftar angka, gunakan titik koma, mis. rata-rata: 2; 4; 6. Hasil eksak ditampilkan di panel Hasil kalkulator terpisah dari uraian AI. Jika hitungan tidak dikenali, Gemini dapat membantu secara umum tetapi hasilnya tidak boleh dianggap verifikasi lokal. Kalkulator dasar dapat digunakan tanpa key; obrolan AI tetap membutuhkan Gemini.

## 6. Struktur kode untuk dipelajari kelompok

```text
BloopAI/
  app.py                      # UI dan state percakapan
  prebuild_index.py           # CLI membangun indeks
  uji_gemini.py               # uji API langsung (memakai kuota)
  assets/                     # CSS dan gambar cadangan
    gambar/                   # avatar 3D
    video/                    # video loading setiap maskot
    gif/                      # GIF pembuka obrolan
  data/                       # dokumen dan daftar situs
  src/
    accounts.py               # pendaftaran dan verifikasi akun lokal
    session_ui.py             # tampilan masuk dan keluar
    calendar_id.py            # sapaan hari besar dan libur semester
    config.py                 # identitas, preset dan direktori
    friends.py                # pemilihan persona, instruksi dialog
    calculator.py             # perhitungan lokal deterministik
    loaders.py                # ekstraksi dokumen dan URL
    text_processing.py        # bersihkan dan potong teks
    vector_store.py           # E5 + FAISS, lazy import
    auto_indexer.py           # fingerprint, re-use dan manifest
    rag_engine.py             # konteks, sumber, Gemini multimodal
    images.py                 # validasi dan resize lampiran
    chat_history.py           # profil dan chat lokal
    ui.py                     # tema, aset dan bacakan
  storage/                    # dibuat otomatis, data privat lokal
  tests/                      # unit test dan integration test
```

Alur: pesan dan lampiran → pemilihan teman, kalkulator dan pencarian dokumen → instruksi peran + data konteks → satu permintaan Gemini → validasi struktur pembicara dan sumber → tampilan jawaban. Mode Hemat/Biasa/Tinggi/Sangat Tinggi memakai thinking level low/medium/high/xhigh pada Gemini Helium, Hydrogen dan Neon sesuai dokumentasi saat diperiksa. Model lain memakai kedalaman yang didukung (opsi khusus tetap fleksibel). Parameter top_k pada model terbaru tidak dipaksakan. Top_k di proyek ini adalah jumlah potongan lokal yang diambil.

Referensi resmi untuk menjelaskan teknologi:
- https://docs.streamlit.io/
- https://aistudio.google.com/docs/models
- https://aistudio.google.com/docs/thinking
- https://aistudio.google.com/docs/structured-output
- https://aistudio.google.com/docs/google-search
- https://huggingface.co/intfloat/multilingual-e5-small
- https://faiss.ai/

## 7. Aset

GIF kejar-kejaran muncul di halaman awal dan setiap kali kamu membuka **Obrolan baru**. Pilih obrolan dari riwayat di panel kiri untuk melanjutkannya.

| Folder | Nama file | Kapan digunakan |
|---|---|---|
| `assets/gambar/` | `Shini_3D.png`, `Arin_3D.png`, `Nini_3D.png`, `Ami_3D.png` | Avatar di percakapan dan pilihan Berpikir |
| `assets/video/` | `Shini_Loading`, `Arin_Loading`, `Nini_Loading`, `Ami_Loading` masing-masing dalam format `.webm` dan `.mp4` | Saat BloopAI menyiapkan jawaban |
| `assets/gif/` | `BlooperAI_Kejar-kejaran.gif` | Halaman obrolan kosong |

**Mengganti aset** cukup dengan menimpa file di folder yang sesuai, mempertahankan nama dan ekstensi, lalu memuat ulang halaman. Contohnya, ganti `Ami_Loading.webm` dan `Ami_Loading.mp4` untuk memperbarui kedua versi video Ami. Browser mengutamakan WebM transparan. Jika hanya punya MP4 baru, pindahkan WebM lama ke luar folder video agar aplikasi memilih MP4.

Video berputar tanpa suara selama jawaban diproses. Pilihan **Teman yang menjawab** dan isi pesan menentukan maskot yang muncul. Coba **Ajak semua teman** untuk melihat keempatnya. Mode **Berpikir** tetap mengatur kedalaman jawaban. Kamu bisa mematikan **Animasi maskot** di **Panduan & tampilan**. Jika video tidak tersedia, avatar muncul sebagai pengganti. Gambar asli di `assets/` tetap tersedia sebagai cadangan.

## 8. Uji dan batasan

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest -q -m "not integration"
.\.venv\Scripts\python.exe -m pytest -q
```

Uji integrasi menggunakan PDF simulasi fiktif dari tests/fixtures dan membutuhkan unduhan model embedding pada percobaan pertama. PDF itu bukan sumber akademik asli, tidak diindeks pada penggunaan normal, dan tidak boleh dianggap aturan universitas. Untuk demo, siapkan API key sendiri, coba satu pertanyaan umum, curhat, prompt Berempat, unggahan gambar, diskon, dokumen dengan halaman, dan pertanyaan terkini. Periksa hasil dan kutipannya secara manual.

- API Gemini, Google Search, dan pembacaan gambar membutuhkan internet. Gambar yang dibaca diperkecil jika perlu dan metadata dihapus; maksimal 6 MB per file. Tiga gambar terakhir dapat dipakai sebagai konteks percakapan. AI tidak menghasilkan gambar maupun video.
- Pencarian dokumen bersifat semantik, bukan jaminan pembacaan seluruh dokumen sekaligus. PDF pindaian membutuhkan OCR eksternal. Crawl mengambil satu halaman per URL.
- API key hanya disimpan di sesi atau .env. Riwayat, profil, gambar, dokumen dan indeks tersimpan local disk tanpa enkripsi. Setiap akun memiliki folder terpisah. Orang yang punya akses ke berkas komputer tetap bisa membacanya. Semua pengguna instalasi dapat memakai kuota key di .env. Untuk memisahkan penggunaan kuota, biarkan .env kosong dan masukkan key lewat sesi pribadi. Gunakan alamat lokal bawaan dan bagikan tautan web untuk akses publik.
- Data percakapan, kutipan yang diperlukan dan gambar dapat terkirim ke Google saat meminta jawaban. Search grounding juga dapat memproses dan menyimpan konteks sesuai ketentuan Google. Matikan pencarian jika diperlukan. Jangan kirim informasi pribadi sensitif tanpa memahami kebijakan layanan. Model dapat keliru, terutama jika bukti kurang atau format perhitungan belum didukung.
- Kode memakai pustaka resmi, versi yang diuji, dan penanganan kegagalan. Pengujian live Gemini membutuhkan API key dan kuota pengguna. Tidak ada klaim semua jawaban AI selalu benar.

## 9. Uji sesuai laporan dosen

PDF pedoman akademik yang resmi harus ditambahkan oleh kelompok. Laporan tugas bukan buku pedoman akademik itu sendiri. Setelah PDF tersedia, unggah melalui Pengaturan Admin, kemudian aktifkan **Mode uji akademik · PDF saja** di bagian Sumber jawaban pada panel kiri dan pilih PDF tersebut. Empat skenario wajib adalah pertanyaan langsung, parafrasa, pertanyaan di luar PDF, dan pertanyaan lanjutan. Lihat SKENARIO_UJI.md.

Mode umum adalah pengembangan tambahan. Jika pertanyaan “Ikan bernapas dengan apa?” diajukan dalam mode umum, mesin mengizinkan Gemini mencari referensi web dan memberikan jawaban. Apabila diajukan dalam mode uji akademik dan isi pedoman tidak membahas ikan, BloopAI harus menyatakan informasi tidak ditemukan.

### Uji Gemini langsung

Isi key sendiri lalu jalankan perintah berikut. Pengujian ini memakai kuota API dan mengirim gambar maskot resmi sebagai contoh multimodal. Untuk tes offline gratis gunakan pytest.

```powershell
.\.venv\Scripts\python.exe uji_gemini.py
```

Untuk PDF yang sebenarnya, sediakan satu pertanyaan yang sudah diketahui jawabannya dari buku pedoman, dengan `--pdf`, `--question` dan `--expected`. Skrip melaporkan keberhasilan atau hal yang perlu diperiksa. Periksa juga isi, kutipan dan nomor halaman secara manual. Jangan menuliskan uji langsung sebagai lulus jika belum dijalankan.

FAQ: BloopAI memakai pengetahuan model Gemini untuk menjawab. Google Search grounding mencari informasi ketika pertanyaan membutuhkan referensi, termasuk saat Gemini menyatakan belum yakin tentang fakta publik. Aplikasi tidak melatih ulang Gemini setiap kali bertanya. Untuk menambah pengetahuan lokal, upload dokumen resmi atau masukkan URL yang dipilih sendiri pada daftar sumber. Jangan mengumpulkan link otomatis dari hasil Google Search grounding menjadi indeks. Lihat [ketentuan Google Search Grounding](https://aistudio.google.com/docs/terms#grounding-with-google-search).
