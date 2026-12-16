# Datasets and content

| File / folder | Rows | What it is | Made by |
|---|---|---|---|
| `ASSISTments_2009_2010/prepared_attempts.csv` | 251,090 | **Real answers of 4,151 students** from the public ASSISTments tutoring dataset, in the application's format. Used to train and evaluate the AI (report Section 6.3). See the README in that folder for the citation and terms. | `tools/prepare_real_data.py` |
| `Tawasol_Symbols/` | 29 images | **Real AAC picture symbols** (Tawasol, Mada Qatar, CC BY-SA 4.0) used on the communication board; `symbols.csv` lists each word in English and Arabic. | Downloaded from Global Symbols |
| `Photos/` | 80 photos + 12 counting pictures | **Real photos** for the games, menus and the talk board photo mode, cropped to 480 px squares. `photos.csv` gives each photo's title, creator, license (CC0, CC BY, CC BY-SA or public domain) and source page. | Wikimedia Commons and Flickr, found with Openverse; prepared by `tools/prepare_photos.py` |
| `Arabic_Audio/` | 59 sounds | **Recorded Arabic words** (board cards and game words), so Arabic speech works on every device, even one without an Arabic voice. `phrases.csv` lists each word with its vowel marks. Spoken by Piper (open-source, offline) with the voice ar_JO-kareem-medium; the voice's training data does not state a license, so the recordings are used only for this non-commercial education project. | `tools/make_arabic_audio.py` |
| `synthetic_attempts.csv` | 60,000 | 200 simulated learners x 300 answers. Used to test the AI pipeline with known effects (report Section 6.3.1); not results about real learners. | `tools/make_synthetic_data.py` (fixed seed 2026, so it is the same every time) |
| `demo_activity_dataset.csv` | 120 | The activity dataset of the example learner "Sara" (a scripted player, so the screens show realistic data): every answer given through the real website (120 answers played by `tools/demo_play.py`). Same columns as the parent's "Export dataset (CSV)" button. | Exported from `instance/autism_app.db` |

Real answers are stored in the `attempts` table of `instance/autism_app.db` and can be exported at any time from
the parent page **Data and AI model -> Export dataset (CSV)**.

## Columns of `synthetic_attempts.csv`

| Column | Meaning |
|---|---|
| learner_key | Simulated learner code (syn-000 to syn-199) |
| timestamp | Date and time of the answer |
| learner_rating | Learner's Elo rating for the skill BEFORE the answer |
| item_rating | Item's Elo difficulty BEFORE the answer |
| correct | 1 = correct, 0 = wrong (the value the model predicts) |
| response_time_ms | Time to answer in milliseconds |
| hints_used | Number of hints used |
| session_minute | Minutes since the play session started |
| activity_type | matching or memory |
| skill | colors, shapes, animals, emotions or numbers |
| source | always "synthetic" |

## Extra columns of `demo_activity_dataset.csv` (the real `attempts` table)

| Column | Meaning |
|---|---|
| attempt_id, learner_id, activity_id | Row, learner and activity numbers |
| score | Elo score S: 1 (correct), 0.8 (correct with a hint or very slow), 0 (wrong) |
| recent_accuracy | Share correct in the previous 5 answers |
| language | en or ar |
| source | real, or demo for the scripted demonstration |
| item_id, difficulty_level | The game item and its level (1-5) |
