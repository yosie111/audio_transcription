# שרת תמלול אודיו בעברית

שרת שמקבל קובץ אודיו ומחזיר תמלול, עם ממשק העלאה (UI) ומבנה מודולרי שבו **החלפת מודל היא שינוי שורה אחת בתצורה — לא שינוי קוד**. המימוש מבוסס על הארכיטקטורה שבמסמך התכנון: תבנית Adapter + Factory מונחית‑תצורה, עיבוד‑מקדים ב‑ffmpeg, ושלושה פרופילי אודיו (קובץ, תא קולי, שיחת מוקד).

## הרצה מהירה

```bash
cd hebrew-asr-server
bash run.sh              # יוצר venv, מתקין תלויות, ומריץ את השרת
# פתחו http://localhost:8000
```

דרוש **ffmpeg** מותקן ב‑PATH (לעיבוד המקדים). ברירת המחדל היא מנוע ההדגמה `mock`, שרץ ללא תלות חיצונית — כך אפשר לבדוק את כל הזרימה (העלאה → עיבוד → תוצאה → UI) מיד, גם בלי GPU או מפתחות API.

## איך עובדת המודולריות

שלושה רכיבים יוצרים את ההפרדה בין הלוגיקה לבין הספק:

1. **ממשק אחיד** (`app/core/base.py`) — כל מנוע מממש את המחלקה המופשטת `Transcriber` ומחזיר `TranscriptionResult` אחיד (קטעים, טקסט מלא, שפה, משך). שאר המערכת לא יודעת באיזה ספק נעשה שימוש.
2. **מרשם שמתמלא לבד** (`app/core/registry.py`) — כל אדפטר נרשם באמצעות הדקורטור `@register("name")`. ה‑Factory מגלה את האדפטרים אוטומטית, כך שאף פעם אין צורך לערוך אותו.
3. **בחירה לפי תצורה** (`config.yaml`) — השדה `provider:` קובע מי פעיל. ה‑UI יכול גם לבקש ספק ספציפי לכל בקשה.

### להחליף מודל — שורה אחת

ב‑`config.yaml`:

```yaml
transcription:
  provider: faster_whisper     # היה: mock
```

זהו. כל שאר התצורה כבר מוגדרת. תלויות המנוע מותקנות בנפרד (למשל `pip install faster-whisper`).

### להוסיף מודל חדש — קובץ אחד

צרו `app/adapters/my_engine.py`:

```python
from app.core.base import Segment, TranscriptionResult, Transcriber
from app.core.registry import register

@register("my_engine")                       # ← נרשם אוטומטית
class MyEngineTranscriber(Transcriber):
    def __init__(self, **params):
        super().__init__(**params)
        # ייבוא תלויות כבדות עושים בתוך המתודות (lazy), לא בראש הקובץ

    def transcribe(self, audio_path, *, language="he", hints=None):
        # ... קראו ל‑API/מודל שלכם ...
        return TranscriptionResult(segments=[...], full_text="...",
                                   language=language, provider=self.name)
```

הוסיפו בלוק תואם תחת `providers:` ב‑`config.yaml`, ושנו את `provider:`. אין נגיעה ב‑Factory או בלוגיקת הצינור.

## המנועים הכלולים

| מפתח | מנוע | הערות |
|------|------|-------|
| `mock` | הדגמה | ללא תלויות; לבדיקת הזרימה וה‑UI |
| `faster_whisper` | ivrit.ai דרך faster‑whisper | **ברירת המחדל המומלצת** — מקומי, פרטי, הטוב ביותר בעברית שיחתית |
| `openai_api` | OpenAI Whisper API | ענן |
| `groq` | Groq · Whisper Turbo | אצווה זולה ומהירה |
| `aws` | AWS Transcribe (batch) | חלופת‑ענן מומלצת; שימושית כ‑`fallback` |

**נפילה חיננית:** אם מוגדר `fallback:` בתצורה (למשל `aws`), בקשה שנכשלת אצל הספק הפעיל מנותבת אליו אוטומטית.

## שלושת פרופילי האודיו

נבחרים ב‑UI (או בשדה `audio_type`) ומשפיעים על העיבוד המקדים (`app/core/preprocess.py`):

- **קובץ מצורף** (`file`) — PCM מונו 16kHz + נרמול עוצמה EBU R128.
- **תא קולי** (`voicemail`) — כנ"ל + הפחתת‑רעש עדינה.
- **שיחת מוקד** (`call_center`) — שומר על 8kHz מקורי (לעולם לא דוגם‑יתר אודיו טלפוני).

## נקודות קצה (API)

| נתיב | תיאור |
|------|-------|
| `GET /` | ממשק ההעלאה |
| `POST /api/transcribe` | מקבל `file` + `language`/`audio_type`/`provider`/`hints`, מחזיר JSON (קטעים, טקסט, SRT) |
| `GET /api/providers` | הספק הפעיל, ה‑fallback, והספקים המוגדרים |
| `GET /health` | בדיקת תקינות |

דוגמה ב‑cURL:

```bash
curl -F file=@call.m4a -F audio_type=call_center -F provider=faster_whisper \
     http://localhost:8000/api/transcribe
```

## אבטחה ופרטיות

- מפתחות API נמשכים ממשתני סביבה (`${OPENAI_API_KEY}` וכו') — אין סודות בקובץ התצורה. ראו `.env.example`.
- קבצים שהועלו נשמרים בתיקייה זמנית ונמחקים מיד בתום הבקשה.
- להקלטות שיחה רגישות, `faster_whisper` המקומי שומר את הנתונים על המכונה — שום דבר לא נשלח לענן.

## מבנה הפרויקט

```
hebrew-asr-server/
├── config.yaml              # בחירת המנוע (שורה אחת) + הגדרות הספקים
├── run.sh
├── requirements.txt
├── .env.example
├── app/
│   ├── main.py              # שרת FastAPI: העלאה→עיבוד→תמלול→JSON/SRT, ומגיש את ה‑UI
│   ├── config.py            # טעינת תצורה + הצבת משתני סביבה
│   ├── srt.py               # ייצוא SRT/TXT
│   ├── core/
│   │   ├── base.py          # הממשק Transcriber + הטיפוסים האחידים
│   │   ├── registry.py      # מרשם אדפטרים (דקורטור @register)
│   │   ├── factory.py       # גילוי אוטומטי + בנייה לפי תצורה
│   │   └── preprocess.py    # עיבוד מקדים ב‑ffmpeg + פרופילי האודיו
│   ├── adapters/            # מנוע = קובץ. הוסיפו כאן.
│   │   ├── mock_adapter.py
│   │   ├── faster_whisper_adapter.py
│   │   ├── openai_adapter.py
│   │   ├── groq_adapter.py
│   │   └── aws_adapter.py
│   └── static/index.html    # ממשק ההעלאה (RTL)
└── tests/test_smoke.py      # בדיקות ללא GPU/רשת/מפתחות
```

## הרחבות אפשריות (תואמות לאותו מבנה)

בידול דוברים (diarization עם pyannote) לשיחות מוקד; חיתוך מבוסס‑VAD לאודיו ארוך; תיקון‑בתר זהיר מבוסס‑LLM; ותור אסינכרוני (Celery/Redis) לאצווה — כולם מתחברים כשלבים בצינור או כאדפטרים, בלי לשנות את הליבה.
