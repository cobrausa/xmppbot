# config.py - ملف الإعدادات المحدث
import os

# إعدادات البوت الأساسية
BOT_CONFIG = {
    'jid': 'fatalnew@xmpp.jp',  # استبدل ب JID البوت الحقيقي
    'password': 'pjzfkbsb22',          # استبدل بكلمة مرور البوت الحقيقية
    'room': 'egypt-syria@conference.jabber.ru',  # الغرفة الرئيسية
    'nick': 'XBot',                # اسم البوت في الغرفة
    'admin_jids': ['aboabdelmalek@xmpp.ru'],  # قائمة المشرفين (بدون مورد)
    'language': 'ar',                     # اللغة الافتراضية: ar للعربية, en للإنجليزية
    'auto_join_rooms': [                  # الغرف التي ينضم إليها البوت تلقائياً
        'egypt-syria@conference.jabber.ru'
    ],
    'command_prefix': '!',                # بادئة الأوامر
    'debug': True,                        # وضع التصحيح
    'server': 'xmpp.jp',         # خادم XMPP (اختياري)
    'port': 5222                          # منفذ XMPP (افتراضي: 5222)
}

# إعدادات الذكاء الاصطناعي
AI_CONFIG = {
    'api_key': 'AIzaSyBVvrFixx2qAg_MyQ-oIp1RPxn_faK2Lb0',  # مفتاح Gemini API
    'default_model': '2.5',               # النموذج الافتراضي: 1.5, 2.5, pro
    'max_conversation_length': 20,        # الحد الأقصى لطول المحادثة
    'temperature': 0.7,                   # درجة الإبداع (0.0 - 1.0)
    'max_tokens': 2000                    # الحد الأقصى للرموز في الرد
}

# إعدادات التصفية
FILTER_CONFIG = {
    'enabled': True,                      # تفعيل نظام التصفية
    'broadcast_interval': 1800,           # فترة البث الدوري (30 دقيقة بالثواني)
    'max_message_length': 10000,            # الحد الأقصى لطول الرسالة
    'max_nick_length': 30,                # الحد الأقصى لطول الاسم
    'anti_spam': True,                    # تفعيل مكافحة السبام
    'anti_profanity': True,               # تفعيل تصفية المحتوى المسيء
    'anti_flood': True,                   # تفعيل مكافحة الفيض
    'repeat_timeout': 30,                 # وقت الانتظار بين الرسائل المكررة
    'repeat_count': 3,                    # عدد التكرارات المسموح بها
    'fast_join_count': 5,                 # عدد مرات الدخول السريع المسموح بها
    'fast_join_time': 10                  # الوقت المسموح للدخول السريع (بالثواني)
}

# مسارات الملفات
FILE_PATHS = {
    'plugins_dir': 'plugins',             # مجلد الملحقات
    'logs_dir': 'logs',                   # مجلد السجلات
    'data_dir': 'data',                   # مجلد البيانات
    'filter_lists': {
        'mufilter': 'plugins/mufilter.txt',    # ملف قوائم التصفية
        'censor': 'plugins/censor.txt'         # ملف الكلمات المسيئة
    }
}

# إعدادات قاعدة البيانات
DATABASE_CONFIG = {
    'type': 'sqlite3',                    # نوع قاعدة البيانات
    'path': 'data/bot.db',                # مسار قاعدة البيانات
    'auto_backup': True,                  # النسخ الاحتياطي التلقائي
    'backup_interval': 86400              # فترة النسخ الاحتياطي (يوم بالثواني)
}

# إعدادات النظام
SYSTEM_CONFIG = {
    'auto_reconnect': True,               # إعادة الاتصال التلقائي
    'reconnect_attempts': 5,              # عدد محاولات إعادة الاتصال
    'reconnect_delay': 5,                 # وقت الانتظار بين المحاولات (بالثواني)
    'log_level': 'INFO',                  # مستوى التسجيل: DEBUG, INFO, WARNING, ERROR
    'message_limit': 4096,                # الحد الأقصى لطول الرسالة المرسلة
    'plugin_auto_reload': False,          # إعادة تحميل الملحقات تلقائياً
    'max_users_in_room': 100,             # الحد الأقصى للمستخدمين في الغرفة
    'rate_limit_per_user': 10,            # الحد الأقصى للأوامر لكل مستخدم في الدقيقة
}

# إعدادات الأمان
SECURITY_CONFIG = {
    'enable_encryption': False,            # تفعيل التشفير
    'verify_ssl': False,                   # التحقق من شهادات SSL
    'allowed_domains': [                  # النطاقات المسموح بها
        'xmpp.example.com',
        'conference.xmpp.example.com'
    ],
    'blocked_jids': [],                   # قائمة JIDs المحظورة
    'max_login_attempts': 3               # الحد الأقصى لمحاولات تسجيل الدخول
}

# إعدادات الواجهة
UI_CONFIG = {
    'show_join_leave_messages': True,     # عرض رسائل الدخول والخروج
    'show_command_usage': True,           # عرض استخدام الأوامر
    'show_errors_to_users': True,         # عرض الأخطاء للمستخدمين
    'color_messages': True,               # تلوين الرسائل
    'emoji_support': True,                # دعم الإيموجي
    'timestamp_format': '%Y-%m-%d %H:%M:%S'  # تنسيق الطابع الزمني
}

# # إعدادات الملحقات
PLUGIN_CONFIG = {
    'auto_load_plugins': True,
    'disabled_plugins': [],  # يمكن إضافة 'acl' هنا إذا أردت تعطيله
    'plugin_timeout': 30,
    'max_plugin_memory': 100,
    
    # إعدادات ACL المحددة
    'acl': {
        'auto_save': True,
        'save_interval': 300,  # حفظ كل 5 دقائق
        'cache_size': 1000,    # حجم كاش المستخدمين
        'default_level': 0,    # المستوى الافتراضي
    }
}
# إنشاء المجلدات إذا لم تكن موجودة
def create_directories():
    """إنشاء المجلدات المطلوبة"""
    directories = [
        FILE_PATHS['plugins_dir'],
        FILE_PATHS['logs_dir'],
        FILE_PATHS['data_dir'],
        os.path.dirname(FILE_PATHS['filter_lists']['mufilter']),
        os.path.dirname(FILE_PATHS['filter_lists']['censor']),
        os.path.dirname(DATABASE_CONFIG['path'])
    ]
    
    for directory in directories:
        if directory and not os.path.exists(directory):
            try:
                os.makedirs(directory, exist_ok=True)
                print(f"✅ تم إنشاء المجلد: {directory}")
            except Exception as e:
                print(f"❌ فشل في إنشاء المجلد {directory}: {e}")

# إنشاء ملفات التصفية الافتراضية إذا لم تكن موجودة
def create_default_filter_files():
    """إنشاء ملفات التصفية الافتراضية"""
    
    # ملف mufilter.txt
    mufilter_content = """# قائمة الأنماط المفلترة
# يمكن إضافة regex أو كلمات مفتاحية
# الكلمات المفتاحية (تطابق جزئي)
spam
ads?
promo.*code
buy.*now
cheap.*price
discount.*offer

# الروابط والمجالات
http://
https://
www\\.
\\.com
\\.org
\\.net
\\.tk
\\.ml
\\.ga

# أنماط السبام
free.*money
win.*prize
click.*here
limited.*time
special.*offer

# حماية الخصوصية
@.*\\.com
@.*\\.org
phone.*number
credit.*card
password
"""

    # ملف censor.txt
    censor_content = """# قائمة الكلمات المسيئة
# الكلمات العربية
سب
شتم
قذف
شتيمة
 insult
abuse
curse
swear
fuck
shit
asshole
bastard
bitch
damn
hell

# كلمات عنصرية
عنصري
 racist
sexist
"""

    filter_files = {
        FILE_PATHS['filter_lists']['mufilter']: mufilter_content,
        FILE_PATHS['filter_lists']['censor']: censor_content
    }
    
    for file_path, content in filter_files.items():
        if not os.path.exists(file_path):
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                print(f"✅ تم إنشاء ملف: {file_path}")
            except Exception as e:
                print(f"❌ فشل في إنشاء ملف {file_path}: {e}")

# التحقق من صحة الإعدادات
def validate_config():
    """التحقق من صحة الإعدادات الأساسية"""
    errors = []
    
    # التحقق من إعدادات البوت
    if BOT_CONFIG['jid'] == 'your_bot@xmpp.example.com':
        errors.append("❌ يرجى تعديل BOT_CONFIG['jid'] ب JID البوت الحقيقي")
    
    if BOT_CONFIG['password'] == 'your_password':
        errors.append("❌ يرجى تعديل BOT_CONFIG['password'] بكلمة مرور البوت الحقيقية")
    
    if not BOT_CONFIG['admin_jids'] or BOT_CONFIG['admin_jids'][0] == 'admin@xmpp.example.com':
        errors.append("❌ يرجى إضافة JIDs المشرفين في BOT_CONFIG['admin_jids']")
    
    # التحقق من مسارات الملفات
    for key, path in FILE_PATHS.items():
        if isinstance(path, str) and not os.path.exists(path):
            try:
                os.makedirs(path, exist_ok=True)
            except Exception as e:
                errors.append(f"❌ لا يمكن إنشاء المجلد {path}: {e}")
    
    return errors

# تهيئة النظام
def initialize_system():
    """تهيئة النظام وإنشاء الملفات والمجلدات المطلوبة"""
    print("🔧 جاري تهيئة النظام...")
    
    # إنشاء المجلدات
    create_directories()
    
    # إنشاء ملفات التصفية الافتراضية
    create_default_filter_files()
    
    # التحقق من صحة الإعدادات
    errors = validate_config()
    
    if errors:
        print("❌ تم اكتشاف أخطاء في الإعدادات:")
        for error in errors:
            print(f"   {error}")
        print("\n📝 يرجى تعديل config.py بإعداداتك الحقيقية قبل تشغيل البوت")
        return False
    else:
        print("✅ تم تحميل إعدادات البوت بنجاح")
        print("🤖 البوت جاهز للتشغيل!")
        return True

# تحميل الإعدادات عند استيراد الملف
if __name__ == "__main__":
    # عند تشغيل الملف مباشرة، نقوم بتهيئة النظام وعرض الإعدادات
    print("⚙️  عرض إعدادات config.py:")
    print(f"• JID البوت: {BOT_CONFIG['jid']}")
    print(f"• الغرفة الرئيسية: {BOT_CONFIG['room']}")
    print(f"• اللغة: {BOT_CONFIG['language']}")
    print(f"• عدد المشرفين: {len(BOT_CONFIG['admin_jids'])}")
    print(f"• تفعيل الذكاء الاصطناعي: {'نعم' if AI_CONFIG['api_key'] != 'YOUR_API_KEY' else 'لا'}")
    print(f"• تفعيل التصفية: {'نعم' if FILTER_CONFIG['enabled'] else 'لا'}")
    
    initialize_system()
else:
    # عند استيراد الملف، نقوم بالتهيئة التلقائية
    initialize_system()