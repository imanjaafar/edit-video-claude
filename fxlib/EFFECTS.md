# fxlib: katalog effect HyperFrames

Library effect original untuk edit video TikTok/Reels (1080×1920). Semua effect dijana
masa build sebagai HTML statik + satu GSAP timeline, jadi ia seek-safe dan deterministik.

```python
import sys; sys.path.insert(0, "../fxlib")
from hfx import FX, FONT_LINKS, extract_frames, palette_from_frame, waveform
fx = FX(theme="pop")          # "pop" (kuning/putih) atau "editorial" (hijau/krim)
fx.kinetic_hook(at=0.1, lines=["STAND", "BESI 360°"])
css, html, js = fx.render()   # masukkan ke dalam <style>, #root dan <script>
```

- Masukkan `FONT_LINKS` dalam `<head>`. Salin `fxlib/sfx/` ke `assets/sfx/` projek.
- Kalau nak jana semula bunyi, jalankan `python3 fxlib/sfx.py fxlib/sfx`.
- Setiap effect auto letak SFX sendiri. Guna `sfx=False` untuk matikan, atau `fx.sound(name, at, vol)` untuk letak bunyi manual.
- Effect yang ada footage perlukan `src` (path video dalam projek) dan `media_start` (saat dalam fail tu).
- Demo semua effect ada dalam `fx-demo/` (`python3 build.py`).

## Panduan pilih (ikut mana yang sesuai)

| # | Effect | Fungsi | Bila sesuai guna | SFX default |
|---|---|---|---|---|
| 01 | `kinetic_hook` | Baris 1 ditaip, baris 2 naik huruf demi huruf | **Hook 0–2s pertama.** Tajuk produk / janji utama | impact + whoosh |
| 02 | `gravity_drop` | Kata kecil italic + kata besar jatuh & melantun | Penegasan satu fakta: "TAKKAN JATUH", "MURAH" | thud |
| 03 | `giant_caption` | Kata tebal atas slab + italic serif | Angka/feature besar: "360°", "RM29" | whoosh + pop |
| 04 | `prompt_bar` | Bar input menaip teks + butang hantar | Buka dengan masalah/carian: "stand ipad yang tak goyang" | keytap + send |
| 05 | `storyboard_deck` | Kad thumbnail bertimbun lalu tersusun | Recap/preview: "ni semua yang korang dapat" | swipe |
| 06 | `icon_strike` | Ikon dipangkah merah lalu jatuh | **Banding/buang alternatif**: "bukan plastik, bukan kayu" | strike |
| 07 | `file_drop` | Fail jatuh ke drop-zone + bar upload | Konten "behind the scenes"/tutorial edit | thud + ding |
| 08 | `nle_timeline` | Timeline editor dengan playhead + waveform | Konten pasal proses edit / "sebelum siap" | swipe |
| 09 | `jiggle_delete` | Mod edit: tile goyang, minus, dipadam | "Buang benda lama, ganti dengan ni" (buku/tin → stand) | pop |
| 10 | `grade_slider` | Garis wipe BEFORE/AFTER atas footage | **Before/after** produk (pencahayaan, hasil, kebersihan) | whoosh |
| 11 | `eyedropper_grade` | Eyedropper ambil warna, palette keluar, grade masuk | Tukar mood/warna, konten aesthetic | click + pop |
| 12 | `film_look` | Grade vintage + grain + vignette + letterbox | Momen emosi/storytelling, intro sinematik | riser |
| 13 | `title_card` | Kad penuh: timecode, tajuk serif, garis | **Pecahan bab**: "BAHAGIAN 2 · Kaki Adjust" | whoosh + impact |
| 14 | `playing_grid` | Grid tile video main serentak | Tunjuk banyak angle/warna/varian sekali gus | pop × n |
| 15 | `reel_feed` | Feed video full-screen yang di-swipe | Social proof / "ramai dah review" / montage | swipe |
| 16 | `video_card` | Kad dengan video kecil + tajuk | Rujuk video lain / "review penuh kat profile" | swipe |
| 17 | `checklist` | Panel senarai ciri, ditanda satu-satu | **Senarai feature** sepanjang video (penjejak progres) | pop |
| 18 | `comment_cta` | Komen ditaip, dihantar, dapat reply | **CTA penutup**: "komen NAK, link masuk DM" | keytap + send + ding |
| 19 | `comment_drop` | Huruf besar jatuh masuk kotak komen | CTA alternatif yang lebih punchy | pop + thud + send |

### Cadangan susunan untuk video review produk (affiliate)

1. **Hook**: `kinetic_hook` atau `prompt_bar` (masalah).
2. **Feature**: `checklist` di tepi + `giant_caption` / `gravity_drop` untuk fakta besar.
3. **Banding**: `icon_strike` (bukan barang biasa) atau `jiggle_delete`.
4. **Bukti**: `grade_slider` (before/after) atau `playing_grid` (semua angle).
5. **CTA**: `comment_cta` / `comment_drop` + caption "link kat bawah".

Elakkan lebih dari 1 effect full-screen (`title_card`, `reel_feed`, `film_look`) dalam video bawah 30s,
dan jangan tindih dua effect di kawasan atas (top ≈ 150–450px) pada masa yang sama.

## Helper

- `extract_frames(video, times, out_dir, width)` → path JPEG (untuk `storyboard_deck`, `file_drop`, `nle_timeline`)
- `palette_from_frame(image, k)` → senarai hex warna dominan (untuk `eyedropper_grade`)
- `waveform(video, t0, t1, bars)` → bar 0..1 (untuk `nle_timeline`)
- `grading_attr(preset_or_dict)` → nilai `data-color-grading` (preset rasmi HyperFrames: `bright-pop`,
  `warm-daylight`, `vintage-wash`, `deep-contrast`, `home-movie-8mm`, `vhs-playback`, ...)

Inspirasi: senarai effect dalam video demo @justyn.ai. Kod, ikon dan bunyi di sini semuanya ditulis
semula dari kosong. Tiada aset atau logo pihak ketiga digunakan.
