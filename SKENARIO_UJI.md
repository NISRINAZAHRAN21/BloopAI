# BloopAI — skenario uji tugas kelompok

Berdasarkan "Laporan Tugas Kelompok: Pembuatan Chatbot" yang diberikan. Uji utama adalah chatbot pedoman akademik berbasis dokumen. Mode umum, persona, pembelajaran, kalkulator, dan pembacaan gambar adalah pengembangan tambahan.

## Persiapan

1. Gunakan Buku Pedoman Akademik PDF resmi yang benar-benar dipilih oleh kelompok, termasuk nama universitas/fakultas dan tahun. Jangan gunakan laporan tugas sebagai pengganti buku pedoman.
2. Isi key Gemini di .env, instal dependensi, dan jalankan prebuild_index.py.
3. Buka BloopAI, unggah pedoman melalui Pengaturan Admin, pilih Pelajari dokumen, aktifkan **Mode uji akademik · PDF saja**, lalu pilih PDF tersebut. Pastikan akses web dinonaktifkan otomatis.
4. Sebelum demo, baca halaman yang akan menjadi jawaban acuan. Isikan jawaban nyata dan nomor halaman di tabel hasil kelompok. Jangan menebak isi PDF.

## Empat skenario wajib laporan

| Uji | Contoh pertanyaan (sesuaikan buku asli) | Hasil yang diharapkan |
|---|---|---|
| 1. Isi dokumen | Berapa maksimum beban SKS untuk mahasiswa? | Menjawab sesuai bagian pedoman yang relevan, mencantumkan halaman dan sumber. |
| 2. Parafrasa | Paling banyak berapa satuan kredit semester yang boleh diambil? | Menemukan informasi yang sama walaupun susunan kata berbeda. |
| 3. Di luar pedoman | Ikan bernapas dengan apa? | Menyatakan informasi tidak ditemukan bila memang tidak dibahas PDF. Tidak mengambil jawaban web atau pengetahuan umum. |
| 4. Pertanyaan lanjutan | Kalau batasnya berapa? (setelah bertanya tentang beban studi) | Menghubungkan pertanyaan dengan topik sebelumnya dan menggunakan bukti dari PDF. |

Gunakan **Obrolan baru** untuk memulai tiap skenario kecuali skenario 4 yang memang membutuhkan konteks.

## Uji fitur tambahan

Matikan mode uji akademik agar semua kemampuan umum aktif.

| Uji | Tindakan / prompt contoh | Pemeriksaan |
|---|---|---|
| Empat karakter | Pilih Berempat lalu "Menurut kalian, bagaimana cara belajar efektif?" | Empat nama berbeda, pesan saling melengkapi. |
| Teman curhat | "SHINI, aku galau dan cuma ingin didengar." | Menanggapi dengan empati, tidak memaksa solusi, web tidak otomatis digunakan. |
| NINI | "NINI, beri pendapat bijak soal keputusan ini" atau pertanyaan olahraga/game. | Karakter dan bidang sesuai. |
| AMI | Lampirkan kode pendek dan minta bantuan debugging. | Penjelasan langkah dan cara memeriksa solusi. |
| Pengetahuan umum | "Ikan nafas dengan apa?" | Jawaban umum tentang insang. Jika pencarian berhasil dan mengembalikan anotasi, sumber web dapat dibuka. |
| Verifikasi otomatis | Berikan istilah publik yang belum dikenal model. | Bila Gemini menandai kebutuhan verifikasi, aplikasi mencoba web satu kali dan menunjukkan sumber yang dikembalikan, atau menyatakan keterbatasan. |
| Pembelajaran lanjutan | "Jelaskan proses fotosintesis dengan bahasa sederhana" lalu "Apa bedanya dengan respirasi?" | Jawaban menjelaskan materi dan memperhatikan konteks sebelumnya. |
| Gambar | Lampirkan gambar resmi keempat maskot dan tanyakan jumlah dan nama karakternya. | Jawaban menyebut empat karakter, SHINI/ARIN/NINI/AMI. Periksa secara manual. |
| Kalkulator | "Harga Rp250.000 diskon 20%" | Panel kalkulator menunjukkan diskon Rp50.000 dan hasil akhir Rp200.000. |
| Indeks | Pelajari PDF, tambah satu dokumen lain, jalankan prebuild_index.py lagi. | Sumber tidak berubah menggunakan kembali vektor lama; file terhapus tidak ikut ditemukan. |
| Tema | Pilih SHINI/ARIN/NINI/AMI dan tema terang/gelap/kontras. | Nama, aksesori dan gambar tidak berubah; aksen tema sesuai. |
| Profil/riwayat | Ubah nama, sematkan chat, buka ulang aplikasi. | Profil dan riwayat lokal tetap tersedia. |
| Gangguan API | Uji tanpa key, atau matikan internet. | Pesan kesalahan informatif; aplikasi tidak keluar sendiri. |

## Hasil pengujian yang benar-benar dilakukan

- Pengujian unit kalkulator, PDF parsing, chunk 500 kata dengan overlap 50, pemilihan persona, UI Streamlit, validasi gambar, serialisasi permintaan SDK Gemini, pembatasan cakupan PDF, logika Google Search dan penanganan gagalnya kuota.
- Pengujian integrasi nyata dengan E5/FAISS dan **PDF simulasi fiktif** pada folder tests/fixtures: pencarian langsung, parafrasa, pengujian cakupan pertanyaan luar dokumen, serta pertanyaan lanjutan. Respons Gemini disimulasikan pada pengujian otomatis; jangan menyatakan jawaban API asli telah diverifikasi.
- Buku pedoman akademik resmi belum diberikan. Empat skenario pada PDF resmi, jawaban model langsung, grounding aktual, dan pembacaan gambar aktual perlu dijalankan dengan API key dan PDF asli.
- Skrip uji_gemini.py menjalankan uji API langsung dengan key dari .env. Gunakan untuk memeriksa semua mode, percakapan grup, curhat, pengetahuan umum/pencarian web, dan gambar. Beberapa uji mungkin memerlukan kuota berbayar sesuai akun.
- Suara browser dan tampilan Windows perlu pemeriksaan manual.

## Tabel hasil kelompok (isi setelah demo langsung)

| No. | Skenario | Jawaban acuan/halaman | Jawaban aktual | Status | Catatan |
|---|---|---|---|---|---|
| 1 | Isi dokumen | | | Belum diuji di PDF resmi | |
| 2 | Parafrasa | | | Belum diuji di PDF resmi | |
| 3 | Di luar pedoman | Tidak ditemukan, jika memang tidak dibahas | | Belum diuji di PDF resmi | |
| 4 | Lanjutan | | | Belum diuji di PDF resmi | |
