# مكتبة إنتاج فيديو وفاق — Wifaq Video Studio

مكتبة محلية لإدارة إنتاج فيديوهات أكاديمية وفاق الرياضي ومسلسل «الموهبة ياسين»: تقسيم الفيديو إلى مقاطع قصيرة، تتبع حصص أدوات التوليد الرسمية، حفظ المراجع والبرومبتات وآخر إطار، التجميع المحلي بـFFmpeg، فحص الإطارات، ونسخة خفيفة للهاتف.

## التشغيل

يلزم Python 3 وFFmpeg مع libass. الملفات `studio.py` و`tools.json` وخطة الحلقة في مجلد واحد، ومعها مجلد `refs`.

```text
python3 studio.py plan trial.json
python3 studio.py next
python3 studio.py spend trial-01 flow_free
python3 studio.py ingest trial-01 clip.mp4
python3 studio.py check trial-01
python3 studio.py approve trial-01
python3 studio.py assemble trial --touches 1.2,2.6,4.1 --music music.mp3
```

## الحدود

- لا إنشاء حسابات ولا ربط صلاحيات ولا دفع ولا نشر دون موافقة صريحة من كوتش يونس كل مرة.
- Google Flow وGemini بحساب المستخدم نفسه؛ المكتبة تجهز البرومبت والصورة وتستلم المقطع وتجمعه.
- العمل داخل الحدود الرسمية لكل أداة فقط؛ لا تجميع حدود عبر حسابات متعددة ولا التفاف على حدود الاستعمال.
- لا أسرار ولا مفاتيح في هذا المستودع، ولا مقاطع ولا صور أطفال حقيقيين.
- أرقام الحصص في `tools.json` موثقة بتاريخ تحققها ومصدرها؛ ما لم يثبت يبقى غير مؤكد.
