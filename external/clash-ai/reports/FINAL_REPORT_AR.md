# تقرير تسليم Clash-AI-Next · 3 ديسمبر 2026

## النسخة الاحتياطية

**VERIFIED** · النسخة المحلية في `C:\AI\Backups\Clash-AI-Next\20261203T152231Z`. اتنسخ 28,861 ملف بحجم حوالي 5.42 GiB، من ضمنهم تاريخ Git، التعديلين المحليين، الأوزان، بيئة Python، التسجيلين وصور التحليل. نجح استرجاع تاريخ Git في clone منفصل من الـ bundle. الـ [جرد](FILE_INVENTORY.json) فيه الأحجام، البصمات ومواقع الاسترجاع. [خطوات الاسترجاع](../docs/RECOVERY.md)

## النشر على GitHub

**VERIFIED** · [Clash-AI-Next](https://github.com/tiktok7daniel-stack/Clash-AI-Next) موجود وهو Private والفرع الافتراضي `main`. فيه commit مبدئي من قبل الترحيل.

**VERIFIED** · Git Credential Manager قدر يجيب فرع `main` الخاص باستخدام HTTPS. صفحة تفعيل الجهاز مبقتش مطلوبة. **BLOCKED** · نشر الـ baseline مستني توثيق شروط مشاركة الأوزان والملفات المرتبطة بيها في تاريخ المشروع. مفيش SHA منشور للمشروع. **NOT RUN** · إنشاء `v0.1.0-baseline` واختبار clone من GitHub.

## النماذج المتحفظة

| الملف | البايت | SHA-256 |
|---|---:|---|
| `models/yolo/clashai_yolo11s.pt` | 19,517,722 | `b0c2afc3c55fbcfbaf467956f03e4feada10f203a44f57003ccfc545d8fd5379` |
| `models/yolo/clashai_yolo11s.json` | 15 | `e79b518d4001649591c1e6006b3ffb39e5e8ae93c70661c6a6b741405119e8c6` |
| `models/placement/model.pt` | 1,090,582 | `e6647067d43ffa6375721358536cd2c2538d82a5ac6689d23522f2356269b648` |
| `models/placement/meta.json` | 1,087 | `63c60ae05c9af2df6ca3289dc50722c9f7afe4b1233e18a26bdecdd0ea1f8a1b` |

قائمة الفئات، إعدادات الموديلات والمصدر في [ملف النماذج](MODEL_MANIFEST.json).

## الاختبارات والأدلة

**VERIFIED** · 193 اختبار نجحوا في 22.43 ثانية، منهم اختبار إعادة تشغيل فيديو 1 FPS. الاستدلال الصناعي اشتغل على RTX 4060 Laptop GPU مع CUDA، واتحمّل نموذج الـ placement. إعادة تشغيل فيديو اللاعب طلّعت نفس الست مقترحات، وفيديو المشاهد خلص من غير مقترحات. [تفاصيل الاختبارات](BASELINE_VALIDATION.md)

**VERIFIED** · فيديوهات `recordings/` وصور `runs/` محفوظة محليًا لحد مراجعة خصوصية اللقطات وشروط مشاركة محتوى اللعبة. ملف `clean-battle.mp4` حجمه 122,479,352 بايت، أكبر من حد GitHub العادي. ملفات `.bak` وبيئة Python والـ caches موجودة في النسخة المحلية. [استرجاع الأدلة](../docs/RECOVERY.md)

المشاكل المفتوحة هي توقيت الفيديو متغير الإطارات، واجهة المشاهد، توافق مسار MuMu الداخلي، قياس زمن المعالجة المباشر، وتقييم جودة القرارات. شغل التسليم اقتصر على `C:\AI\clash-ai` والنسخة الاحتياطية وقاعدة المعرفة. مشروع FirstLight ومستودع upstream فضلوا من غير تعديل.
