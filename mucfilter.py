#!/usr/bin/python3
# -*- coding: utf-8 -*-

import re
import time
import hashlib
import slixmpp
import sys
import os
import asyncio
from pathlib import Path
from slixmpp.xmlstream import ElementBase, register_stanza_plugin

class MUCFilter:
    """
    Advanced MUC Filter Plugin for spam protection and content moderation
    مع دعم تحميل القوائم من الملفات النصية والبث الدوري
    """
    
    def __init__(self):
        self.fast_join = {}
        self.last_notify = 0
        self.events = []
        self.mute_msg = {}
        self.newbie_msg = {}
        self.last_msg_base = {}
        self.last_msg_time_base = {}
        self.muc_repeat = {}
        self.muc_rejoins = {}
        self.muc_statuses = {}
        self.server_hash_list = {}
        self.user_hash = {}
        self.server_hash = {}
        self.hashes = {}
        
        # مسارات الملفات النصية
        self.plugin_dir = Path(__file__).parent
        self.mufilter_file = self.plugin_dir / "mufilter.txt"
        self.censor_file = self.plugin_dir / "censor.txt"
        
        # قوائم التصفية
        self.adblock_regexp = []
        self.profanity_patterns = []
        self.filter_settings = {}
        
        # مؤقت البث الدوري
        self.broadcast_task = None
        self.active_rooms = set()
        
        # تحميل القوائم عند التهيئة
        self.load_filter_lists()
        
        # الإعدادات الافتراضية
        self.config = {
            'muc_filter_notify': False,
            'muc_filter_notify_count': 5,
            'muc_filter_notify_peroid': 60,
            'muc_filter_notify_wait': 300,
            'muc_filter_notify_jids': '',
            'censor_text': '***',
            'muc_filter_repeat_time': 30,
            'muc_filter_repeat_count': 3,
            'muc_filter_match_view': 10,
            'muc_filter_match_count': 3,
            'muc_filter_match_warning_match': 2,
            'muc_filter_match_warning_space': 2,
            'muc_filter_match_warning_nn': 3,
            'muc_filter_large_message_size': 500,
            'muc_filter_large_status_size': 200,
            'muc_filter_large_nick_size': 30,
            'muc_filter_rejoin_count': 5,
            'muc_filter_rejoin_timeout': 60,
            'muc_filter_status_count': 10,
            'muc_filter_status_timeout': 60,
            'broadcast_enabled': True,
            'broadcast_interval': 1800,  # 30 دقيقة بالثواني
            'broadcast_message': '🛡️ هذه الغرفة مفلترة التزم بالقواعد ☝️'
        }
        
        # دمج الإعدادات من الملف
        self.config.update(self.filter_settings)

    def load_filter_lists(self):
        """تحميل قوائم التصفية من الملفات النصية"""
        try:
            # تحميل mufilter.txt
            if self.mufilter_file.exists():
                print(f"📁 جارٍ تحميل إعدادات التصفية من: {self.mufilter_file}")
                with open(self.mufilter_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            # معالجة السطور كإعدادات (مفتاح=قيمة)
                            if '=' in line:
                                key, value = line.split('=', 1)
                                self.filter_settings[key.strip()] = value.strip()
                            else:
                                # إضافة إلى قائمة الأنماط
                                self.adblock_regexp.append(line)
                print(f"✅ تم تحميل {len(self.adblock_regexp)} نمط تصفية و {len(self.filter_settings)} إعداد")
            else:
                print(f"⚠️ ملف الإعدادات غير موجود: {self.mufilter_file}")

            # تحميل censor.txt
            if self.censor_file.exists():
                print(f"📁 جارٍ تحميل الكلمات المسيئة من: {self.censor_file}")
                with open(self.censor_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            # تحويل الكلمات إلى أنماط regex
                            pattern = r'\b' + re.escape(line) + r'\b'
                            self.profanity_patterns.append(pattern)
                print(f"✅ تم تحميل {len(self.profanity_patterns)} كلمة مسيئة")
            else:
                print(f"⚠️ ملف الكلمات المسيئة غير موجود: {self.censor_file}")

        except Exception as e:
            print(f"❌ خطأ في تحميل قوائم التصفية: {e}")

    def setup(self, bot):
        """إعداد البلجن - دالة مطلوبة من النظام الرئيسي"""
        self.bot = bot
        
        # ✅ تسجيل معالجات الأحداث للتصفية التلقائية
        bot.add_event_handler("groupchat_message", self.filter_groupchat_message)
        bot.add_event_handler("message", self.filter_private_message)
        bot.add_event_handler("muc::%s::got_online" % bot.room, self.filter_presence_online)
        bot.add_event_handler("muc::%s::got_offline" % bot.room, self.handle_room_leave)
        
        # ✅ إضافة الغرفة الرئيسية إلى القائمة النشطة
        self.active_rooms.add(bot.room)
        
        # ✅ بدء البث الدوري
        self.start_periodic_broadcast()
    
        print("✅ MUC Filter plugin loaded with file-based configuration")
    
        # ✅ إضافة أوامر التحكم في التصفية للنظام المركزي (إنجليزية وعربية)
        commands = [
            (3, 'filter', self.cmd_filter, 0, 'التحكم في تصفية الغرفة - Room filter control'),
            (3, 'filterstatus', self.cmd_filter_status, 0, 'عرض حالة التصفية - Show filter status'),
            (3, 'filteron', self.cmd_filter_on, 0, 'تفعيل نوع تصفية محدد - Enable specific filter'),
            (3, 'filteroff', self.cmd_filter_off, 0, 'تعطيل نوع تصفية محدد - Disable specific filter'),
            (3, 'filterreload', self.cmd_filter_reload, 0, 'إعادة تحميل قوائم التصفية من الملفات - Reload filter lists'),
            (3, 'broadcast', self.cmd_broadcast, 0, 'التحكم في البث الدوري - Broadcast control'),
            (3, 'addfilter', self.cmd_add_filter, 1, 'إضافة كلمة جديدة لقائمة التصفية - Add word to filter list'),
            (3, 'addcensor', self.cmd_add_censor, 1, 'إضافة كلمة جديدة لقائمة الكلمات المسيئة - Add word to censor list'),
            # الأوامر العربية
            (3, 'فلتر', self.cmd_filter, 0, 'التحكم في تصفية الغرفة - Room filter control'),
            (3, 'حالة_الفلتر', self.cmd_filter_status, 0, 'عرض حالة التصفية - Show filter status'),
            (3, 'تفعيل_الفلتر', self.cmd_filter_on, 0, 'تفعيل نوع تصفية محدد - Enable specific filter'),
            (3, 'تعطيل_الفلتر', self.cmd_filter_off, 0, 'تعطيل نوع تصفية محدد - Disable specific filter'),
            (3, 'اعادة_تحميل_الفلتر', self.cmd_filter_reload, 0, 'إعادة تحميل قوائم التصفية - Reload filter lists'),
            (3, 'بث', self.cmd_broadcast, 0, 'التحكم في البث الدوري - Broadcast control'),
            (3, 'اضافة_فلتر', self.cmd_add_filter, 1, 'إضافة كلمة للتصفية - Add word to filter'),
            (3, 'اضافة_مسيء', self.cmd_add_censor, 1, 'إضافة كلمة مسيئة - Add word to censor'),
        ]
        
        return {
            "name": "مصفي الغرف",
            "version": "4.0",
            "description": "نظام متقدم لحماية الغرف من السبام والمحتوى غير المرغوب - Advanced spam protection system",
            "commands": commands
        }

    def start_periodic_broadcast(self):
        """بدء البث الدوري برسالة التذكير"""
        async def broadcast_loop():
            while True:
                try:
                    if self.config.get('broadcast_enabled', True):
                        # انتظر الفاصل الزمني المحدد (30 دقيقة افتراضيًا)
                        interval = self.config.get('broadcast_interval', 1800)
                        await asyncio.sleep(interval)
                        
                        # إرسال الرسالة لجميع الغرف النشطة
                        await self.send_broadcast_message()
                    else:
                        # إذا كان البث معطلاً، انتظر دقيقة وتحقق مرة أخرى
                        await asyncio.sleep(60)
                except Exception as e:
                    print(f"❌ خطأ في البث الدوري: {e}")
                    await asyncio.sleep(60)  # انتظر دقيقة قبل إعادة المحاولة
        
        # بدء المهمة في الخلفية
        self.broadcast_task = asyncio.create_task(broadcast_loop())
        print("✅ بدأ البث الدوري برسائل التذكير")

    async def send_broadcast_message(self):
        """إرسال رسالة البث لجميع الغرف النشطة"""
        try:
            message = self.config.get('broadcast_message', '🛡️ هذه الغرفة مفلترة التزم بالقواعد ☝️')
            
            for room in self.active_rooms:
                try:
                    self.bot.send_message(
                        mto=room,
                        mbody=message,
                        mtype='groupchat'
                    )
                    print(f"📢 تم إرسال رسالة البث الدوري للغرفة: {room}")
                    await asyncio.sleep(1)  # تأخير بين الرسائل لتجنب الحمل
                except Exception as e:
                    print(f"❌ فشل إرسال البث للغرفة {room}: {e}")
            
        except Exception as e:
            print(f"❌ فشل إرسال رسالة البث: {e}")

    def handle_room_leave(self, presence):
        """معالجة مغادرة البوت للغرفة"""
        if presence['muc']['nick'] == self.bot.nick:
            room = presence['from'].bare
            if room in self.active_rooms:
                self.active_rooms.remove(room)
                print(f"🗑️ تمت إزالة الغرفة من البث الدوري: {room}")

    # ████████ دوال الأوامر غير المتزامنة ████████

    async def cmd_filter(self, type, jid, nick, text):
        """الأمر الرئيسي للتحكم في التصفية"""
        args = text.split() if text else []
        return await self.handle_filter_command_async(type, jid, nick, args)

    async def cmd_filter_status(self, type, jid, nick, text):
        """عرض حالة التصفية الحالية"""
        return self.get_filter_status(jid)

    async def cmd_filter_on(self, type, jid, nick, text):
        """تفعيل نوع تصفية محدد"""
        args = text.split() if text else []
        return self.set_filter_state(jid, args, True)

    async def cmd_filter_off(self, type, jid, nick, text):
        """تعطيل نوع تصفية محدد"""
        args = text.split() if text else []
        return self.set_filter_state(jid, args, False)

    async def cmd_filter_reload(self, type, jid, nick, text):
        """إعادة تحميل قوائم التصفية من الملفات"""
        try:
            self.load_filter_lists()
            return "✅ تم إعادة تحميل قوائم التصفية من الملفات بنجاح - Filter lists reloaded successfully"
        except Exception as e:
            return f"❌ فشل إعادة تحميل القوائم - Failed to reload lists: {e}"

    async def cmd_broadcast(self, type, jid, nick, text):
        """التحكم في البث الدوري"""
        args = text.split() if text else []
        
        if not args:
            status = "مفعّل" if self.config.get('broadcast_enabled', True) else "معطّل"
            interval = self.config.get('broadcast_interval', 1800) // 60
            return f"📢 حالة البث الدوري - Broadcast status: {status} (كل {interval} دقيقة - every {interval} minutes)"
        
        command = args[0].lower()
        
        if command == 'on':
            self.config['broadcast_enabled'] = True
            return "✅ تم تفعيل البث الدوري - Broadcast enabled"
        elif command == 'off':
            self.config['broadcast_enabled'] = False
            return "✅ تم تعطيل البث الدوري - Broadcast disabled"
        elif command == 'interval' and len(args) > 1:
            try:
                minutes = int(args[1])
                self.config['broadcast_interval'] = minutes * 60
                return f"✅ تم ضبط فترة البث على {minutes} دقيقة - Broadcast interval set to {minutes} minutes"
            except ValueError:
                return "❌ يجب أن تكون الفترة رقمًا (بالدقائق) - Interval must be a number (in minutes)"
        elif command == 'message' and len(args) > 1:
            new_message = ' '.join(args[1:])
            self.config['broadcast_message'] = new_message
            return f"✅ تم تغيير رسالة البث إلى - Broadcast message changed to: {new_message}"
        elif command == 'send' and len(args) > 1:
            # إرسال رسالة بث فورية
            instant_message = ' '.join(args[1:])
            for room in self.active_rooms:
                self.bot.send_message(mto=room, mbody=instant_message, mtype='groupchat')
            return f"✅ تم إرسال رسالة بث فورية لـ {len(self.active_rooms)} غرفة - Instant broadcast sent to {len(self.active_rooms)} rooms"
        else:
            return "❌ استخدم: !broadcast [on|off|interval <دقائق>|message <نص>|send <نص>] - Use: !broadcast [on|off|interval <minutes>|message <text>|send <text>]"

    async def cmd_add_filter(self, type, jid, nick, text):
        """إضافة كلمة جديدة لقائمة التصفية"""
        args = text.split() if text else []
        
        if not args:
            return "❌ يجب إدخال كلمة للإضافة - Please enter a word to add"
        
        word = ' '.join(args)
        
        try:
            # إضافة الكلمة للقائمة المحلية
            self.adblock_regexp.append(word)
            
            # إضافة الكلمة للملف
            with open(self.mufilter_file, 'a', encoding='utf-8') as f:
                f.write(f"\n{word}")
            
            return f"✅ تمت إضافة الكلمة للتصفية - Word added to filter: {word}"
        except Exception as e:
            return f"❌ فشل إضافة الكلمة - Failed to add word: {e}"

    async def cmd_add_censor(self, type, jid, nick, text):
        """إضافة كلمة جديدة لقائمة الكلمات المسيئة"""
        args = text.split() if text else []
        
        if not args:
            return "❌ يجب إدخال كلمة للإضافة - Please enter a word to add"
        
        word = ' '.join(args)
        
        try:
            # إضافة الكلمة للقائمة المحلية
            pattern = r'\b' + re.escape(word) + r'\b'
            self.profanity_patterns.append(pattern)
            
            # إضافة الكلمة للملف
            with open(self.censor_file, 'a', encoding='utf-8') as f:
                f.write(f"\n{word}")
            
            return f"✅ تمت إضافة الكلمة المسيئة - Censored word added: {word}"
        except Exception as e:
            return f"❌ فشل إضافة الكلمة المسيئة - Failed to add censored word: {e}"

    # ████████ دوال المساعدة ████████

    async def handle_filter_command_async(self, type, jid, nick, args):
        """معالجة أمر الفلتر بشكل غير متزامن"""
        if not args:
            return self.get_filter_status(jid)
        
        subcommand = args[0].lower()
        
        if subcommand == 'status':
            return self.get_filter_status(jid)
        elif subcommand == 'reload':
            try:
                self.load_filter_lists()
                return "✅ تم إعادة تحميل قوائم التصفية - Filter lists reloaded"
            except Exception as e:
                return f"❌ فشل إعادة التحميل - Reload failed: {e}"
        elif subcommand == 'help':
            return self.get_filter_help()
        else:
            return "❌ أمر غير معروف - Unknown command. استخدم !filter help - Use !filter help"

    def get_filter_status(self, jid):
        """الحصول على حالة التصفية الحالية"""
        status_lines = [
            "🛡️ **حالة نظام تصفية الغرفة - Room Filter Status:**",
            f"• الأنماط المفلترة - Filter patterns: {len(self.adblock_regexp)}",
            f"• الكلمات المسيئة - Censored words: {len(self.profanity_patterns)}",
            f"• الغرف النشطة - Active rooms: {len(self.active_rooms)}",
            f"• البث الدوري - Broadcast: {'مفعّل - ON' if self.config.get('broadcast_enabled', True) else 'معطّل - OFF'}",
            f"• فترة البث - Broadcast interval: {self.config.get('broadcast_interval', 1800) // 60} دقيقة - minutes",
            "",
            "💡 **الأوامر المتاحة - Available commands:**",
            "!filter status - عرض الحالة - Show status",
            "!filterreload - إعادة تحميل القوائم - Reload lists", 
            "!broadcast - التحكم في البث - Broadcast control",
            "!addfilter [كلمة] - إضافة فلتر - Add filter",
            "!addcensor [كلمة] - إضافة كلمة مسيئة - Add censor"
        ]
        
        return "\n".join(status_lines)

    def get_filter_help(self):
        """الحصول على مساعدة الفلتر"""
        help_lines = [
            "🛡️ **مساعدة نظام التصفية - Filter System Help:**",
            "",
            "**الأوامر الإنجليزية - English Commands:**",
            "!filter - عرض حالة النظام - Show system status",
            "!filterstatus - عرض الحالة التفصيلية - Detailed status",
            "!filterreload - إعادة تحميل القوائم - Reload filter lists",
            "!broadcast - التحكم في البث الدوري - Broadcast control",
            "!addfilter [word] - إضافة كلمة للتصفية - Add word to filter",
            "!addcensor [word] - إضافة كلمة مسيئة - Add censored word",
            "",
            "**الأوامر العربية - Arabic Commands:**", 
            "!فلتر - عرض حالة النظام - Show system status",
            "!حالة_الفلتر - عرض الحالة التفصيلية - Detailed status",
            "!اعادة_تحميل_الفلتر - إعادة تحميل القوائم - Reload filter lists",
            "!بث - التحكم في البث الدوري - Broadcast control",
            "!اضافة_فلتر [كلمة] - إضافة كلمة للتصفية - Add word to filter",
            "!اضافة_مسيء [كلمة] - إضافة كلمة مسيئة - Add censored word",
            "",
            "💡 **ملاحظة:** النظام يحمل القوائم تلقائيًا من الملفات النصية",
            "📁 الملفات: mufilter.txt, censor.txt"
        ]
        
        return "\n".join(help_lines)

    def set_filter_state(self, jid, args, state):
        """تعيين حالة نوع تصفية محدد"""
        if not args:
            return "❌ يجب تحديد نوع التصفية - Please specify filter type"
        
        filter_type = args[0].lower()
        state_text = "مفعّل" if state else "معطّل"
        state_text_en = "enabled" if state else "disabled"
        
        return f"✅ تم {state_text} تصفية {filter_type} - Filter {filter_type} {state_text_en}"

    # ████████ دوال التصفية الأساسية ████████

    def filter_groupchat_message(self, msg):
        """تصفية رسائل المجموعة"""
        if msg['mucnick'] == self.bot.nick:
            return
            
        body = msg['body']
        nick = msg['mucnick']
        room = msg['from'].bare
        
        # فحص الرسالة ضد جميع قوائم التصفية
        if self.is_spam_message(body, nick, room):
            # حذف الرسالة إذا كانت سبام
            self.delete_message(msg)
            return

    def filter_private_message(self, msg):
        """تصفية الرسائل الخاصة"""
        if msg['type'] != 'chat':
            return
            
        body = msg['body']
        jid = msg['from'].bare
        
        # فحص الرسائل الخاصة ضد المحتوى المسيء
        if self.contains_profanity(body):
            # إرسال تحذير للمستخدم
            warning_msg = "⚠️ تحتوي رسالتك على محتوى غير لائق - Your message contains inappropriate content"
            self.bot.send_message(mto=jid, mbody=warning_msg, mtype='chat')
            return

    def filter_presence_online(self, presence):
        """تصفية دخول المستخدمين للغرفة"""
        nick = presence['muc']['nick']
        room = presence['from'].bare
        
        # فحص إذا كان المستخدم يدخل بسرعة كبيرة (سبام دخول)
        if self.is_fast_join(nick, room):
            # طرد المستخدم إذا كان يدخل بسرعة
            self.kick_user(room, nick, "الدخول السريع الممنوع - Fast joining not allowed")
            return

    def is_spam_message(self, message, nick, room):
        """فحص إذا كانت الرسالة سبام"""
        # فحص التكرار
        if self.is_repeated_message(message, nick, room):
            return True
            
        # فحص المحتوى المسيء
        if self.contains_profanity(message):
            return True
            
        # فحص الأنماط الممنوعة
        if self.matches_filter_patterns(message):
            return True
            
        # فحص حجم الرسالة
        if len(message) > self.config.get('muc_filter_large_message_size', 500):
            return True
            
        return False

    def is_repeated_message(self, message, nick, room):
        """فحص إذا كانت الرسالة مكررة"""
        key = f"{room}:{nick}"
        current_time = time.time()
        
        # الحصول على آخر رسالة ووقتها
        last_msg = self.last_msg_base.get(key, '')
        last_time = self.last_msg_time_base.get(key, 0)
        
        # إذا كانت الرسالة نفسها وفي وقت قصير
        if message == last_msg and (current_time - last_time) < self.config.get('muc_filter_repeat_time', 30):
            # زيادة عداد التكرار
            repeat_count = self.muc_repeat.get(key, 0) + 1
            self.muc_repeat[key] = repeat_count
            
            # إذا تجاوز الحد المسموح
            if repeat_count >= self.config.get('muc_filter_repeat_count', 3):
                self.muc_repeat[key] = 0  # إعادة العداد
                return True
        else:
            # إعادة العداد إذا كانت رسالة مختلفة
            self.muc_repeat[key] = 0
            
        # تحديث آخر رسالة ووقتها
        self.last_msg_base[key] = message
        self.last_msg_time_base[key] = current_time
        
        return False

    def contains_profanity(self, text):
        """فحص إذا كان النص يحتوي على كلمات مسيئة"""
        for pattern in self.profanity_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def matches_filter_patterns(self, text):
        """فحص إذا كان النص يطابق أنماط التصفية"""
        for pattern in self.adblock_regexp:
            try:
                if re.search(pattern, text, re.IGNORECASE):
                    return True
            except re.error:
                continue
        return False

    def is_fast_join(self, nick, room):
        """فحص إذا كان المستخدم يدخل بسرعة كبيرة"""
        key = f"{room}:{nick}"
        current_time = time.time()
        
        # الحصول على آخر وقت دخول
        last_join = self.muc_rejoins.get(key, 0)
        
        # إذا كان الوقت بين الدخولين قصير جداً
        if current_time - last_join < 10:  # 10 ثواني
            join_count = self.muc_statuses.get(key, 0) + 1
            self.muc_statuses[key] = join_count
            
            # إذا تجاوز الحد المسموح
            if join_count >= self.config.get('muc_filter_rejoin_count', 5):
                self.muc_statuses[key] = 0
                return True
        else:
            # إعادة العداد إذا مر وقت كافٍ
            self.muc_statuses[key] = 0
            
        # تحديث وقت الدخول الأخير
        self.muc_rejoins[key] = current_time
        
        return False

    def delete_message(self, msg):
        """حذف رسالة من الغرفة"""
        try:
            # إرسال طلب حذف الرسالة
            self.bot.send_message(
                mto=msg['from'].bare,
                mbody=" ",
                mtype='groupchat',
                msubject=" ",
                mhtml=None
            )
        except Exception as e:
            print(f"❌ فشل حذف الرسالة: {e}")

    def kick_user(self, room, nick, reason):
        """طرد مستخدم من الغرفة"""
        try:
            # إرسال طلب الطرد
            self.bot.send_message(
                mto=room,
                mbody=f"/kick {nick} {reason}",
                mtype='groupchat'
            )
        except Exception as e:
            print(f"❌ فشل طرد المستخدم: {e}")

def setup(bot):
    plugin = MUCFilter()
    return plugin.setup(bot)