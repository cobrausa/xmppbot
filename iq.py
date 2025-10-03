# plugins/iq.py
import slixmpp
import asyncio
import sys
import time
import sqlite3
import hashlib
import re
from datetime import datetime
from slixmpp.xmlstream import ElementBase, ET
from slixmpp.plugins.xep_0092 import Version
from slixmpp.plugins.xep_0054 import VCardTemp

class IQPlugin:
    """
    IQ Management Plugin with real version detection and banning
    Provides real user client detection, vCard, PM control, and version-based banning
    """
    
    def __init__(self):
        self.name = "IQPlugin"
        self.version = "4.0"
        self.description = "Real user client detection, vCard, PM management, and version banning"
        self.bot = None
        
        # Storage for user client information
        self.user_client_cache = {}  # {room: {nick: {name, version, os, resource, jid}}}
        self.pm_settings = {}  # PM settings per room: {room: True/False}
        
        # Default PM setting (enabled by default)
        self.default_pm_enabled = True
        
    def setup(self, bot):
        """Plugin setup function"""
        self.bot = bot
        
        # Register XEP plugins
        try:
            bot.register_plugin('xep_0092')  # Software Version
            bot.register_plugin('xep_0054')  # vCard
            print("✅ XEP-0092 and XEP-0054 plugins registered")
        except Exception as e:
            print(f"⚠️ Failed to register XEP plugins: {e}")
        
        # Initialize database tables
        self.init_database()
        
        # Register event handlers
        bot.add_event_handler("groupchat_message", self.handle_iq_commands)
        bot.add_event_handler("message", self.handle_private_iq_commands)
        bot.add_event_handler("muc::%s::got_online" % bot.room, self.handle_user_join)
        bot.add_event_handler("muc::%s::got_offline" % bot.room, self.handle_user_leave)
        bot.add_event_handler("presence", self.handle_presence)
        
        print(f"✅ IQ Plugin loaded: {self.name}")
        
        # تعريف الأوامر (الإنجليزية والعربية)
        commands = [
            # English Commands
            (1, 'ver', self.cmd_ver, 0, 'Get user client version'),
            (1, 'version', self.cmd_ver, 0, 'Get user client version'),
            (1, 'vcard', self.cmd_vcard, 0, 'Get user vCard'),
            (0, 'pm', self.cmd_pm, 0, 'Show PM status'),
            (3, 'pmon', self.cmd_pmon, 0, 'Enable private messages (Moderators+)'),
            (3, 'pmoff', self.cmd_pmoff, 0, 'Disable private messages (Moderators+)'),
            (1, 'client', self.cmd_client, 0, 'Detailed client info'),
            (1, 'clients', self.cmd_clients, 0, 'List clients in room'),
            (5, 'banver', self.cmd_banver, 1, 'Ban specific client version (Moderators+)'),
            (5, 'unbanver', self.cmd_unbanver, 1, 'Unban client version (Moderators+)'),
            (5, 'bannedvers', self.cmd_bannedvers, 0, 'Show banned versions (Moderators+)'),
            (5, 'banclient', self.cmd_banclient, 1, 'Ban entire client (Moderators+)'),
            (5, 'unbanclient', self.cmd_unbanclient, 1, 'Unban client (Moderators+)'),
            
            # Arabic Commands - إضافة الأوامر العربية
            (1, 'إصدار', self.cmd_ver_ar, 0, 'الحصول على إصدار عميل المستخدم'),
            (1, 'الإصدار', self.cmd_ver_ar, 0, 'الحصول على إصدار عميل المستخدم'),
            (1, 'بطاقة', self.cmd_vcard_ar, 0, 'الحصول على بطاقة المستخدم vCard'),
            (0, 'رسائل', self.cmd_pm_ar, 0, 'عرض حالة الرسائل الخاصة'),
            (3, 'تفعيل_الرسائل', self.cmd_pmon_ar, 0, 'تفعيل الرسائل الخاصة (للمشرفين+)'),
            (3, 'تعطيل_الرسائل', self.cmd_pmoff_ar, 0, 'تعطيل الرسائل الخاصة (للمشرفين+)'),
            (1, 'عميل', self.cmd_client_ar, 0, 'معلومات مفصلة عن العميل'),
            (1, 'العملاء', self.cmd_clients_ar, 0, 'عرض العملاء في الغرفة'),
            (5, 'حظر_إصدار', self.cmd_banver_ar, 1, 'حظر إصدار عميل محدد (للمشرفين+)'),
            (5, 'رفع_حظر_إصدار', self.cmd_unbanver_ar, 1, 'رفع حظر إصدار عميل (للمشرفين+)'),
            (5, 'المحظورين', self.cmd_bannedvers_ar, 0, 'عرض الإصدارات المحظورة (للمشرفين+)'),
            (5, 'حظر_عميل', self.cmd_banclient_ar, 1, 'حظر عميل بالكامل (للمشرفين+)'),
            (5, 'رفع_حظر_عميل', self.cmd_unbanclient_ar, 1, 'رفع حظر عميل (للمشرفين+)'),
        ]
        
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "commands": commands
        }

    def init_database(self):
        """تهيئة جداول قاعدة البيانات"""
        try:
            cursor = self.bot.db.connection.cursor()
            
            # جدول الإصدارات المحظورة
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS banned_clients (
                    room TEXT,
                    client_name TEXT,
                    client_version TEXT,
                    resource_pattern TEXT,
                    ban_type TEXT, -- 'version', 'client', 'resource'
                    banned_by TEXT,
                    banned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    reason TEXT,
                    PRIMARY KEY (room, client_name, client_version, resource_pattern)
                )
            ''')
            
            # جدول إعدادات الرسائل الخاصة
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS pm_settings (
                    room TEXT PRIMARY KEY,
                    pm_enabled BOOLEAN DEFAULT 1,
                    updated_by TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            self.bot.db.connection.commit()
            print("✅ IQ Plugin database tables initialized")
            
        except Exception as e:
            print(f"❌ Failed to initialize IQ plugin database: {e}")

    # ████████ دوال الأوامر غير المتزامنة (الإنجليزية) ████████

    async def cmd_ver(self, type, jid, nick, text):
        """Get user version - REAL implementation"""
        args = text.split() if text else []
        return await self.get_user_version_real(type, jid, nick, args, 'en')

    async def cmd_vcard(self, type, jid, nick, text):
        """Get user vCard - REAL implementation"""
        args = text.split() if text else []
        return await self.get_user_vcard_real(type, jid, nick, args, 'en')

    async def cmd_pm(self, type, jid, nick, text):
        """Show PM status"""
        return await self.manage_pm_settings_async(type, jid, nick, 'status', '', 'en')

    async def cmd_pmon(self, type, jid, nick, text):
        """Enable PM"""
        return await self.manage_pm_settings_async(type, jid, nick, 'enable', text, 'en')

    async def cmd_pmoff(self, type, jid, nick, text):
        """Disable PM"""
        return await self.manage_pm_settings_async(type, jid, nick, 'disable', text, 'en')

    async def cmd_client(self, type, jid, nick, text):
        """Get client info - REAL implementation"""
        args = text.split() if text else []
        return await self.get_client_info_real(type, jid, nick, args, 'en')

    async def cmd_clients(self, type, jid, nick, text):
        """List clients - REAL implementation"""
        return await self.list_clients_real(type, jid, nick, 'en')

    async def cmd_banver(self, type, jid, nick, text):
        """Ban specific client version - REAL implementation"""
        return await self.ban_version_real(type, jid, nick, text, 'en')

    async def cmd_unbanver(self, type, jid, nick, text):
        """Unban client version - REAL implementation"""
        return await self.unban_version_real(type, jid, nick, text, 'en')

    async def cmd_bannedvers(self, type, jid, nick, text):
        """Show banned versions - REAL implementation"""
        return await self.show_banned_versions_real(type, jid, nick, 'en')

    async def cmd_banclient(self, type, jid, nick, text):
        """Ban entire client - REAL implementation"""
        return await self.ban_client_real(type, jid, nick, text, 'en')

    async def cmd_unbanclient(self, type, jid, nick, text):
        """Unban client - REAL implementation"""
        return await self.unban_client_real(type, jid, nick, text, 'en')

    # ████████ دوال الأوامر غير المتزامنة (العربية) ████████

    async def cmd_ver_ar(self, type, jid, nick, text):
        """الحصول على إصدار المستخدم - تنفيذ حقيقي"""
        args = text.split() if text else []
        return await self.get_user_version_real(type, jid, nick, args, 'ar')

    async def cmd_vcard_ar(self, type, jid, nick, text):
        """الحصول على بطاقة المستخدم - تنفيذ حقيقي"""
        args = text.split() if text else []
        return await self.get_user_vcard_real(type, jid, nick, args, 'ar')

    async def cmd_pm_ar(self, type, jid, nick, text):
        """عرض حالة الرسائل الخاصة"""
        return await self.manage_pm_settings_async(type, jid, nick, 'status', '', 'ar')

    async def cmd_pmon_ar(self, type, jid, nick, text):
        """تفعيل الرسائل الخاصة"""
        return await self.manage_pm_settings_async(type, jid, nick, 'enable', text, 'ar')

    async def cmd_pmoff_ar(self, type, jid, nick, text):
        """تعطيل الرسائل الخاصة"""
        return await self.manage_pm_settings_async(type, jid, nick, 'disable', text, 'ar')

    async def cmd_client_ar(self, type, jid, nick, text):
        """الحصول على معلومات العميل - تنفيذ حقيقي"""
        args = text.split() if text else []
        return await self.get_client_info_real(type, jid, nick, args, 'ar')

    async def cmd_clients_ar(self, type, jid, nick, text):
        """عرض العملاء - تنفيذ حقيقي"""
        return await self.list_clients_real(type, jid, nick, 'ar')

    async def cmd_banver_ar(self, type, jid, nick, text):
        """حظر إصدار عميل محدد - تنفيذ حقيقي"""
        return await self.ban_version_real(type, jid, nick, text, 'ar')

    async def cmd_unbanver_ar(self, type, jid, nick, text):
        """رفع حظر إصدار عميل - تنفيذ حقيقي"""
        return await self.unban_version_real(type, jid, nick, text, 'ar')

    async def cmd_bannedvers_ar(self, type, jid, nick, text):
        """عرض الإصدارات المحظورة - تنفيذ حقيقي"""
        return await self.show_banned_versions_real(type, jid, nick, 'ar')

    async def cmd_banclient_ar(self, type, jid, nick, text):
        """حظر عميل بالكامل - تنفيذ حقيقي"""
        return await self.ban_client_real(type, jid, nick, text, 'ar')

    async def cmd_unbanclient_ar(self, type, jid, nick, text):
        """رفع حظر عميل - تنفيذ حقيقي"""
        return await self.unban_client_real(type, jid, nick, text, 'ar')

    # ████████ دوال التحقق من الصلاحيات ████████

    async def has_moderator_privileges_async(self, user_jid, user_nick, room):
        """التحقق من صلاحية المشرف عبر النظام غير المتزامن"""
        try:
            access_level = await self.bot.access_control.get_user_access_level_async(room, user_jid, user_nick)
            return access_level.value >= 5  # MODERATOR_NONE أو أعلى
        except Exception as e:
            print(f"❌ Error checking moderator privileges: {e}")
            return False

    # ████████ معالجة الأوامر ████████

    def handle_iq_commands(self, msg):
        """معالجة أوامر IQ في الدردشة الجماعية"""
        if msg['mucnick'] != self.bot.nick and msg['body'].startswith('!'):
            command = msg['body'][1:].split()[0].lower()
            
            iq_commands = ['ver', 'version', 'vcard', 'pm', 'pmon', 'pmoff', 'client', 'clients', 
                          'banver', 'unbanver', 'bannedvers', 'banclient', 'unbanclient',
                          'إصدار', 'الإصدار', 'بطاقة', 'رسائل', 'تفعيل_الرسائل', 'تعطيل_الرسائل',
                          'عميل', 'العملاء', 'حظر_إصدار', 'رفع_حظر_إصدار', 'المحظورين', 'حظر_عميل', 'رفع_حظر_عميل']
            
            if command in iq_commands:
                asyncio.create_task(self.process_iq_command_async(msg, command))

    def handle_private_iq_commands(self, msg):
        """معالجة أوامر IQ في الرسائل الخاصة"""
        if msg['type'] == 'chat' and msg['body'].startswith('!'):
            command = msg['body'][1:].split()[0].lower()
            
            iq_commands = ['ver', 'version', 'vcard', 'pm', 'pmon', 'pmoff', 'client', 'clients',
                          'banver', 'unbanver', 'bannedvers', 'banclient', 'unbanclient',
                          'إصدار', 'الإصدار', 'بطاقة', 'رسائل', 'تفعيل_الرسائل', 'تعطيل_الرسائل',
                          'عميل', 'العملاء', 'حظر_إصدار', 'رفع_حظر_إصدار', 'المحظورين', 'حظر_عميل', 'رفع_حظر_عميل']
            
            if command in iq_commands:
                asyncio.create_task(self.process_iq_command_async(msg, command, is_private=True))

    async def process_iq_command_async(self, msg, command, is_private=False):
        """معالجة أوامر IQ غير المتزامنة"""
        try:
            user_jid = msg['from'].bare
            user_nick = msg['mucnick'] if not is_private else user_jid.split('@')[0]
            room = msg['from'].bare if not is_private else self.bot.room
            
            parts = msg['body'].split()
            args = parts[1:] if len(parts) > 1 else []
            
            # تحديد اللغة بناءً على الأمر
            lang = 'ar' if any(arabic_cmd in command for arabic_cmd in 
                             ['إصدار', 'بطاقة', 'رسائل', 'تفعيل', 'تعطيل', 'عميل', 'العملاء', 'حظر', 'رفع', 'المحظورين']) else 'en'
            
            # تنفيذ الأمر
            if command in ['ver', 'version', 'إصدار', 'الإصدار']:
                response = await self.get_user_version_real('groupchat' if not is_private else 'chat', 
                                                           room, user_nick, args, lang)
            elif command in ['vcard', 'بطاقة']:
                response = await self.get_user_vcard_real('groupchat' if not is_private else 'chat', 
                                                         room, user_nick, args, lang)
            elif command in ['pm', 'رسائل']:
                response = await self.manage_pm_settings_async('groupchat' if not is_private else 'chat', 
                                                             room, user_nick, 'status', '', lang)
            elif command in ['pmon', 'تفعيل_الرسائل']:
                response = await self.manage_pm_settings_async('groupchat' if not is_private else 'chat', 
                                                             room, user_nick, 'enable', '', lang)
            elif command in ['pmoff', 'تعطيل_الرسائل']:
                response = await self.manage_pm_settings_async('groupchat' if not is_private else 'chat', 
                                                             room, user_nick, 'disable', '', lang)
            elif command in ['client', 'عميل']:
                response = await self.get_client_info_real('groupchat' if not is_private else 'chat', 
                                                          room, user_nick, args, lang)
            elif command in ['clients', 'العملاء']:
                response = await self.list_clients_real('groupchat' if not is_private else 'chat', 
                                                       room, user_nick, lang)
            elif command in ['banver', 'حظر_إصدار']:
                response = await self.ban_version_real('groupchat' if not is_private else 'chat', 
                                                      room, user_nick, ' '.join(args), lang)
            elif command in ['unbanver', 'رفع_حظر_إصدار']:
                response = await self.unban_version_real('groupchat' if not is_private else 'chat', 
                                                        room, user_nick, ' '.join(args), lang)
            elif command in ['bannedvers', 'المحظورين']:
                response = await self.show_banned_versions_real('groupchat' if not is_private else 'chat', 
                                                               room, user_nick, lang)
            elif command in ['banclient', 'حظر_عميل']:
                response = await self.ban_client_real('groupchat' if not is_private else 'chat', 
                                                     room, user_nick, ' '.join(args), lang)
            elif command in ['unbanclient', 'رفع_حظر_عميل']:
                response = await self.unban_client_real('groupchat' if not is_private else 'chat', 
                                                       room, user_nick, ' '.join(args), lang)
            else:
                response = self._get_message("❌ Unknown IQ command", "❌ أمر IQ غير معروف", lang)
            
            await self.send_response_async(msg, response, is_private)
                
        except Exception as e:
            error_msg = self._get_message(f"❌ Error processing IQ command: {str(e)}", 
                                        f"❌ خطأ في معالجة أمر IQ: {str(e)}", lang)
            await self.send_response_async(msg, error_msg, is_private)

    async def send_response_async(self, msg, response, is_private):
        """إرسال الرد للمستخدم"""
        try:
            if is_private:
                self.bot.send_message(mto=msg['from'].bare, mbody=response, mtype='chat')
            else:
                self.bot.send_message(mto=msg['from'].bare, mbody=response, mtype='groupchat')
        except Exception as e:
            print(f"❌ فشل إرسال الرد: {e}")

    # ████████ دوال المساعدة للترجمة ████████

    def _get_message(self, english_text, arabic_text, lang='en'):
        """Get message in appropriate language"""
        return arabic_text if lang == 'ar' else english_text

    def _translate_common_terms(self, text, lang='en'):
        """ترجمة المصطلحات الشائعة في النص"""
        if lang == 'ar':
            translations = {
                "Kicked by admin": "تم الطرد بواسطة الإدارة",
                "Banned by admin": "تم الحظر بواسطة الإدارة",
                "kicked": "طرد",
                "banned": "حظر",
                "unbanned": "رفع الحظر",
                "muted": "كتم",
                "unmuted": "رفع الكتم",
                "promoted": "ترقية",
                "demoted": "تنزيل",
                "joined": "انضم",
                "left": "غادر",
                "restart": "إعادة تشغيل",
                "shutdown": "إيقاف",
                "User not found": "المستخدم غير موجود",
                "No vCard available": "لا توجد بطاقة متاحة",
                "No reason provided": "لم يتم تقديم سبب",
                "Client version banned": "إصدار العميل محظور",
                "Client banned": "العميل محظور"
            }
            
            for eng, arb in translations.items():
                text = text.replace(eng, arb)
        
        return text

    # ████████ كشف إصدار العميل الحقيقي ████████

    async def get_user_version_real(self, type, room, requester_nick, args, lang='en'):
        """الحصول على إصدار برنامج المستخدم - تنفيذ حقيقي"""
        if len(args) < 1:
            target_nick = requester_nick
        else:
            target_nick = args[0]
        
        try:
            # البحث في التخزين المؤقت أولاً
            if (room in self.user_client_cache and 
                target_nick in self.user_client_cache[room]):
                client_info = self.user_client_cache[room][target_nick]
                return self.format_version_response(target_nick, client_info, lang)
            
            # جلب معلومات العميل الحقيقية
            client_info = await self.get_real_client_info(room, target_nick)
            if client_info:
                return self.format_version_response(target_nick, client_info, lang)
            else:
                return self._get_message(f"❌ No client information for {target_nick}", 
                                       f"❌ لا توجد معلومات عميل لـ {target_nick}", lang)
            
        except Exception as e:
            return self._get_message(f"❌ Failed to get version for {target_nick}: {str(e)}", 
                                   f"❌ فشل الحصول على الإصدار لـ {target_nick}: {str(e)}", lang)

    async def get_real_client_info(self, room, nick):
        """الحصول على معلومات العميل الحقيقية"""
        try:
            # البحث في قائمة megabase للبوت
            for user in self.bot.megabase:
                if user[0] == room and user[1] == nick:
                    jid = str(user[4])
                    resource = jid.split('/')[1] if '/' in jid else 'default'
                    
                    # تحليل معلومات العميل من الـ resource و JID
                    client_info = self.analyze_real_client_info(jid, resource)
                    return client_info
            
            return None
        except Exception as e:
            print(f"❌ فشل الحصول على معلومات العميل الحقيقية: {e}")
            return None

    def analyze_real_client_info(self, jid, resource):
        """تحليل معلومات العميل الحقيقية من JID و resource"""
        resource_lower = resource.lower()
        
        # قاعدة بيانات العملاء المعروفة وأنماطها
        client_patterns = {
            'Conversations': {
                'patterns': ['conversations', 'conv', 'atalk'],
                'version_pattern': r'conversations[\.\s]*([\d.]+)',
                'default_os': 'Android'
            },
            'Gajim': {
                'patterns': ['gajim', 'gjm'],
                'version_pattern': r'gajim[\.\s]*([\d.]+)',
                'default_os': 'Windows'
            },
            'Dino': {
                'patterns': ['dino'],
                'version_pattern': r'dino[\.\s]*([\d.]+)',
                'default_os': 'Linux'
            },
            'Monal': {
                'patterns': ['monal'],
                'version_pattern': r'monal[\.\s]*([\d.]+)',
                'default_os': 'iOS'
            },
            'Pidgin': {
                'patterns': ['pidgin', 'pgm'],
                'version_pattern': r'pidgin[\.\s]*([\d.]+)',
                'default_os': 'Windows'
            },
            'Spark': {
                'patterns': ['spark'],
                'version_pattern': r'spark[\.\s]*([\d.]+)',
                'default_os': 'Windows'
            },
            'Psi+': {
                'patterns': ['psi', 'psi+'],
                'version_pattern': r'psi\+?[\.\s]*([\d.]+)',
                'default_os': 'Windows'
            },
            'Swift': {
                'patterns': ['swift'],
                'version_pattern': r'swift[\.\s]*([\d.]+)',
                'default_os': 'Android'
            },
            'Movim': {
                'patterns': ['movim'],
                'version_pattern': r'movim[\.\s]*([\d.]+)',
                'default_os': 'Web'
            }
        }
        
        # اكتشاف العميل
        detected_client = 'Unknown'
        detected_version = 'Unknown'
        detected_os = 'Unknown'
        
        for client_name, client_data in client_patterns.items():
            for pattern in client_data['patterns']:
                if pattern in resource_lower:
                    detected_client = client_name
                    
                    # استخراج الإصدار
                    version_match = re.search(client_data['version_pattern'], resource_lower)
                    if version_match:
                        detected_version = version_match.group(1)
                    else:
                        # محاولة استخراج أي إصدار
                        version_match = re.search(r'[\d.]+', resource_lower)
                        if version_match:
                            detected_version = version_match.group()
                    
                    detected_os = client_data['default_os']
                    break
        
        # كشف نظام التشغيل من الـ resource
        os_info = self.detect_real_os(resource_lower)
        if os_info != 'Unknown':
            detected_os = os_info
        
        return {
            "name": detected_client,
            "version": detected_version,
            "os": detected_os,
            "resource": resource,
            "jid": jid
        }

    def detect_real_os(self, resource):
        """كشف نظام التشغيل الحقيقي من الـ resource"""
        if any(os in resource for os in ['android', 'mobile', 'phone']):
            return "Android"
        elif any(os in resource for os in ['ios', 'iphone', 'ipad']):
            return "iOS"
        elif any(os in resource for os in ['windows', 'win']):
            return "Windows"
        elif any(os in resource for os in ['linux', 'ubuntu', 'debian', 'fedora']):
            return "Linux"
        elif any(os in resource for os in ['mac', 'osx', 'macos']):
            return "macOS"
        elif any(os in resource for os in ['web', 'browser']):
            return "Web"
        else:
            return "Unknown"

    def format_version_response(self, nick, client_info, lang='en'):
        """تنسيق استجابة الإصدار للعرض"""
        if lang == 'ar':
            return f"🖥️ {nick}: {client_info['name']} {client_info['version']} ({client_info['os']})"
        else:
            return f"🖥️ {nick}: {client_info['name']} {client_info['version']} ({client_info['os']})"

    # ████████ إدارة vCard الحقيقية ████████

    async def get_user_vcard_real(self, type, room, requester_nick, args, lang='en'):
        """الحصول على vCard للمستخدم - تنفيذ حقيقي"""
        if len(args) < 1:
            target_nick = requester_nick
        else:
            target_nick = args[0]
        
        try:
            # استخدام XEP-0054 الحقيقي لطلب vCard
            vcard_info = await self.request_real_vcard(room, target_nick)
            return self.format_vcard_response(target_nick, vcard_info, lang)
            
        except Exception as e:
            return self._get_message(f"❌ Failed to get vCard for {target_nick}: {str(e)}", 
                                   f"❌ فشل الحصول على vCard لـ {target_nick}: {str(e)}", lang)

    async def request_real_vcard(self, room, nick):
        """طلب vCard حقيقي باستخدام XEP-0054"""
        try:
            # البحث عن JID المستخدم
            user_jid = await self.get_user_jid_from_nick(room, nick)
            if not user_jid:
                return {"error": "User not found"}
            
            # استخدام XEP-0054 لطلب vCard
            vcard = await self.bot.plugin['xep_0054'].get_vcard(jid=user_jid)
            
            if vcard:
                vcard_info = {
                    "fn": vcard.find('{vcard-temp}FN'),
                    "nick": vcard.find('{vcard-temp}NICKNAME'),
                    "locality": vcard.find('{vcard-temp}ADR/{vcard-temp}LOCALITY'),
                    "has_photo": vcard.find('{vcard-temp}PHOTO') is not None
                }
                
                # تنظيف القيم
                for key in vcard_info:
                    if vcard_info[key] is not None:
                        vcard_info[key] = vcard_info[key].text
                    else:
                        vcard_info[key] = "غير متوفر"
                
                return vcard_info
            else:
                return {"error": "No vCard available"}
                
        except Exception as e:
            print(f"❌ فشل طلب vCard: {e}")
            return {"error": str(e)}

    def format_vcard_response(self, nick, vcard_info, lang='en'):
        """تنسيق استجابة vCard للعرض"""
        if "error" in vcard_info:
            error_msg = self._get_message(vcard_info['error'], vcard_info['error'], lang)
            return f"❌ {error_msg}"
        
        if lang == 'ar':
            response = f"📇 بطاقة {nick}:\n"
            response += f"• الاسم: {vcard_info.get('fn', 'غير متوفر')}\n"
            response += f"• الاسم المستعار: {vcard_info.get('nick', 'غير متوفر')}\n"
            response += f"• المدينة: {vcard_info.get('locality', 'غير متوفر')}\n"
            response += f"• الصورة: {'✅ متوفرة' if vcard_info.get('has_photo') else '❌ غير متوفرة'}"
        else:
            response = f"📇 vCard for {nick}:\n"
            response += f"• Name: {vcard_info.get('fn', 'Not available')}\n"
            response += f"• Nickname: {vcard_info.get('nick', 'Not available')}\n"
            response += f"• City: {vcard_info.get('locality', 'Not available')}\n"
            response += f"• Photo: {'✅ Available' if vcard_info.get('has_photo') else '❌ Not available'}"
        
        return response

    # ████████ أوامر حظر الإصدارات الحقيقية ████████

    async def ban_version_real(self, type, room, user_nick, text, lang='en'):
        """حظر إصدار عميل معين - تنفيذ حقيقي"""
        try:
            # التحقق من الصلاحيات
            user_jid = await self.get_user_jid_from_nick(room, user_nick)
            if not await self.has_moderator_privileges_async(user_jid, user_nick, room):
                return self._get_message("❌ You need at least moderator privileges to ban versions", 
                                       "❌ تحتاج إلى صلاحية مشرف على الأقل لحظر الإصدارات", lang)
            
            if not text:
                return self._get_message("❌ Usage: !banver <version> or !banver <client> <version>", 
                                       "❌ الاستخدام: !حظر_إصدار <الإصدار> أو !حظر_إصدار <العميل> <الإصدار>", lang)
            
            parts = text.split()
            if len(parts) == 1:
                # حظر إصدار فقط
                version = parts[0]
                return await self.ban_client_version(room, user_nick, version, None, lang)
            elif len(parts) >= 2:
                # حظر عميل وإصدار معين
                client = parts[0]
                version = parts[1]
                reason = ' '.join(parts[2:]) if len(parts) > 2 else self._get_message("No reason provided", "لم يتم تقديم سبب", lang)
                return await self.ban_client_version(room, user_nick, version, client, reason, lang)
            else:
                return self._get_message("❌ Usage: !banver <version> or !banver <client> <version> [reason]", 
                                       "❌ الاستخدام: !حظر_إصدار <الإصدار> أو !حظر_إصدار <العميل> <الإصدار> [سبب]", lang)
                
        except Exception as e:
            return self._get_message(f"❌ Failed to ban version: {str(e)}", 
                                   f"❌ فشل حظر الإصدار: {str(e)}", lang)

    async def ban_client_version(self, room, banned_by, version, client=None, reason="", lang='en'):
        """حظر إصدار عميل معين"""
        try:
            cursor = self.bot.db.connection.cursor()
            
            if client:
                # حظر عميل وإصدار معين
                cursor.execute('''
                    INSERT OR REPLACE INTO banned_clients 
                    (room, client_name, client_version, resource_pattern, ban_type, banned_by, reason)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (room, client, version, f"{client}.*", 'version', banned_by, reason))
                
                # طرد المستخدمين الذين يستخدمون هذا الإصدار
                kicked_count = await self.kick_banned_version_users(room, client, version)
                
                self.bot.db.connection.commit()
                if lang == 'ar':
                    return f"✅ تم حظر {client} {version} - تم طرد {kicked_count} مستخدم"
                else:
                    return f"✅ Banned {client} {version} - kicked {kicked_count} users"
            else:
                # حظر إصدار في أي عميل
                cursor.execute('''
                    INSERT OR REPLACE INTO banned_clients 
                    (room, client_name, client_version, resource_pattern, ban_type, banned_by, reason)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (room, 'ANY', version, f".*{version}.*", 'version', banned_by, reason))
                
                # طرد المستخدمين الذين يستخدمون هذا الإصدار
                kicked_count = await self.kick_banned_version_users(room, 'ANY', version)
                
                self.bot.db.connection.commit()
                if lang == 'ar':
                    return f"✅ تم حظر الإصدار {version} في جميع العملاء - تم طرد {kicked_count} مستخدم"
                else:
                    return f"✅ Banned version {version} in all clients - kicked {kicked_count} users"
                
        except Exception as e:
            return self._get_message(f"❌ Failed to ban version: {str(e)}", 
                                   f"❌ فشل حظر الإصدار: {str(e)}", lang)

    async def kick_banned_version_users(self, room, client, version):
        """طرد المستخدمين الذين يستخدمون الإصدار المحظور"""
        try:
            kicked_count = 0
            
            if room in self.user_client_cache:
                for nick, client_info in self.user_client_cache[room].items():
                    if client == 'ANY' or client_info['name'] == client:
                        if client_info['version'] == version:
                            # طرد المستخدم
                            if await self.kick_user(room, nick, f"Client version banned: {client} {version}"):
                                kicked_count += 1
            
            return kicked_count
        except Exception as e:
            print(f"❌ فشل طرد المستخدمين: {e}")
            return 0

    async def kick_user(self, room, nick, reason):
        """طرد مستخدم من الغرفة"""
        try:
            await self.bot.plugin['xep_0045'].set_role(
                room, nick, 'none', reason=reason
            )
            print(f"✅ تم طرد {nick} من {room}: {reason}")
            return True
        except Exception as e:
            print(f"❌ فشل طرد {nick}: {e}")
            return False

    async def unban_version_real(self, type, room, user_nick, text, lang='en'):
        """إلغاء حظر إصدار عميل - تنفيذ حقيقي"""
        try:
            # التحقق من الصلاحيات
            user_jid = await self.get_user_jid_from_nick(room, user_nick)
            if not await self.has_moderator_privileges_async(user_jid, user_nick, room):
                return self._get_message("❌ You need at least moderator privileges to unban versions", 
                                       "❌ تحتاج إلى صلاحية مشرف على الأقل لإلغاء حظر الإصدارات", lang)
            
            if not text:
                return self._get_message("❌ Usage: !unbanver <version> or !unbanver <client> <version>", 
                                       "❌ الاستخدام: !رفع_حظر_إصدار <الإصدار> أو !رفع_حظر_إصدار <العميل> <الإصدار>", lang)
            
            parts = text.split()
            if len(parts) == 1:
                # إلغاء حظر إصدار فقط
                version = parts[0]
                return await self.unban_client_version(room, version, None, lang)
            elif len(parts) >= 2:
                # إلغاء حظر عميل وإصدار معين
                client = parts[0]
                version = parts[1]
                return await self.unban_client_version(room, version, client, lang)
            else:
                return self._get_message("❌ Usage: !unbanver <version> or !unbanver <client> <version>", 
                                       "❌ الاستخدام: !رفع_حظر_إصدار <الإصدار> أو !رفع_حظر_إصدار <العميل> <الإصدار>", lang)
                
        except Exception as e:
            return self._get_message(f"❌ Failed to unban version: {str(e)}", 
                                   f"❌ فشل إلغاء حظر الإصدار: {str(e)}", lang)

    async def unban_client_version(self, room, version, client=None, lang='en'):
        """إلغاء حظر إصدار عميل معين"""
        try:
            cursor = self.bot.db.connection.cursor()
            
            if client:
                cursor.execute('''
                    DELETE FROM banned_clients 
                    WHERE room = ? AND client_name = ? AND client_version = ?
                ''', (room, client, version))
            else:
                cursor.execute('''
                    DELETE FROM banned_clients 
                    WHERE room = ? AND client_version = ? AND client_name = 'ANY'
                ''', (room, version))
            
            self.bot.db.connection.commit()
            
            if cursor.rowcount > 0:
                if lang == 'ar':
                    return f"✅ تم إلغاء حظر {client + ' ' if client else ''}{version}"
                else:
                    return f"✅ Unbanned {client + ' ' if client else ''}{version}"
            else:
                if lang == 'ar':
                    return f"❌ لم يتم العثور على حظر لـ {client + ' ' if client else ''}{version}"
                else:
                    return f"❌ No ban found for {client + ' ' if client else ''}{version}"
                
        except Exception as e:
            return self._get_message(f"❌ Failed to unban version: {str(e)}", 
                                   f"❌ فشل إلغاء حظر الإصدار: {str(e)}", lang)

    async def ban_client_real(self, type, room, user_nick, text, lang='en'):
        """حظر عميل كامل - تنفيذ حقيقي"""
        try:
            # التحقق من الصلاحيات
            user_jid = await self.get_user_jid_from_nick(room, user_nick)
            if not await self.has_moderator_privileges_async(user_jid, user_nick, room):
                return self._get_message("❌ You need at least moderator privileges to ban clients", 
                                       "❌ تحتاج إلى صلاحية مشرف على الأقل لحظر العملاء", lang)
            
            if not text:
                return self._get_message("❌ Usage: !banclient <client_name> [reason]", 
                                       "❌ الاستخدام: !حظر_عميل <اسم_العميل> [سبب]", lang)
            
            parts = text.split()
            client_name = parts[0]
            reason = ' '.join(parts[1:]) if len(parts) > 1 else self._get_message("No reason provided", "لم يتم تقديم سبب", lang)
            
            return await self.ban_entire_client(room, user_nick, client_name, reason, lang)
                
        except Exception as e:
            return self._get_message(f"❌ Failed to ban client: {str(e)}", 
                                   f"❌ فشل حظر العميل: {str(e)}", lang)

    async def ban_entire_client(self, room, banned_by, client_name, reason, lang='en'):
        """حظر عميل كامل بجميع إصداراته"""
        try:
            cursor = self.bot.db.connection.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO banned_clients 
                (room, client_name, client_version, resource_pattern, ban_type, banned_by, reason)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (room, client_name, 'ALL', f"{client_name}.*", 'client', banned_by, reason))
            
            # طرد جميع المستخدمين الذين يستخدمون هذا العميل
            kicked_count = await self.kick_banned_client_users(room, client_name)
            
            self.bot.db.connection.commit()
            if lang == 'ar':
                return f"✅ تم حظر عميل {client_name} بالكامل - تم طرد {kicked_count} مستخدم"
            else:
                return f"✅ Banned client {client_name} entirely - kicked {kicked_count} users"
                
        except Exception as e:
            return self._get_message(f"❌ Failed to ban client: {str(e)}", 
                                   f"❌ فشل حظر العميل: {str(e)}", lang)

    async def kick_banned_client_users(self, room, client_name):
        """طرد جميع المستخدمين الذين يستخدمون العميل المحظور"""
        try:
            kicked_count = 0
            
            if room in self.user_client_cache:
                for nick, client_info in self.user_client_cache[room].items():
                    if client_info['name'] == client_name:
                        # طرد المستخدم
                        if await self.kick_user(room, nick, f"Client banned: {client_name}"):
                            kicked_count += 1
            
            return kicked_count
        except Exception as e:
            print(f"❌ فشل طرد مستخدمي العميل: {e}")
            return 0

    async def unban_client_real(self, type, room, user_nick, text, lang='en'):
        """إلغاء حظر عميل - تنفيذ حقيقي"""
        try:
            # التحقق من الصلاحيات
            user_jid = await self.get_user_jid_from_nick(room, user_nick)
            if not await self.has_moderator_privileges_async(user_jid, user_nick, room):
                return self._get_message("❌ You need at least moderator privileges to unban clients", 
                                       "❌ تحتاج إلى صلاحية مشرف على الأقل لإلغاء حظر العملاء", lang)
            
            if not text:
                return self._get_message("❌ Usage: !unbanclient <client_name>", 
                                       "❌ الاستخدام: !رفع_حظر_عميل <اسم_العميل>", lang)
            
            client_name = text.strip()
            return await self.unban_entire_client(room, client_name, lang)
                
        except Exception as e:
            return self._get_message(f"❌ Failed to unban client: {str(e)}", 
                                   f"❌ فشل إلغاء حظر العميل: {str(e)}", lang)

    async def unban_entire_client(self, room, client_name, lang='en'):
        """إلغاء حظر عميل كامل"""
        try:
            cursor = self.bot.db.connection.cursor()
            
            cursor.execute('''
                DELETE FROM banned_clients 
                WHERE room = ? AND client_name = ? AND ban_type = 'client'
            ''', (room, client_name))
            
            self.bot.db.connection.commit()
            
            if cursor.rowcount > 0:
                if lang == 'ar':
                    return f"✅ تم إلغاء حظر عميل {client_name} بالكامل"
                else:
                    return f"✅ Unbanned client {client_name} entirely"
            else:
                if lang == 'ar':
                    return f"❌ لم يتم العثور على حظر لعميل {client_name}"
                else:
                    return f"❌ No ban found for client {client_name}"
                
        except Exception as e:
            return self._get_message(f"❌ Failed to unban client: {str(e)}", 
                                   f"❌ فشل إلغاء حظر العميل: {str(e)}", lang)

    async def show_banned_versions_real(self, type, room, user_nick, lang='en'):
        """عرض الإصدارات المحظورة - تنفيذ حقيقي"""
        try:
            # التحقق من الصلاحيات
            user_jid = await self.get_user_jid_from_nick(room, user_nick)
            if not await self.has_moderator_privileges_async(user_jid, user_nick, room):
                return self._get_message("❌ You need at least moderator privileges to view banned versions", 
                                       "❌ تحتاج إلى صلاحية مشرف على الأقل لعرض الإصدارات المحظورة", lang)
            
            cursor = self.bot.db.connection.cursor()
            cursor.execute('''
                SELECT client_name, client_version, ban_type, banned_by, banned_at, reason 
                FROM banned_clients WHERE room = ?
            ''', (room,))
            
            banned_list = cursor.fetchall()
            
            if not banned_list:
                return self._get_message("ℹ️ No banned versions in this room", 
                                       "ℹ️ لا توجد إصدارات محظورة في هذه الغرفة", lang)
            
            if lang == 'ar':
                response = "🚫 **الإصدارات والعملاء المحظورة:**\n"
                for ban in banned_list:
                    client_name, client_version, ban_type, banned_by, banned_at, reason = ban
                    
                    if ban_type == 'version':
                        if client_name == 'ANY':
                            ban_info = f"الإصدار {client_version} (جميع العملاء)"
                        else:
                            ban_info = f"{client_name} {client_version}"
                    elif ban_type == 'client':
                        ban_info = f"عميل {client_name} (بالكامل)"
                    
                    response += f"• {ban_info} - بواسطة {banned_by}\n"
                    response += f"  السبب: {reason} - في {banned_at}\n\n"
            else:
                response = "🚫 **Banned Versions and Clients:**\n"
                for ban in banned_list:
                    client_name, client_version, ban_type, banned_by, banned_at, reason = ban
                    
                    if ban_type == 'version':
                        if client_name == 'ANY':
                            ban_info = f"Version {client_version} (All clients)"
                        else:
                            ban_info = f"{client_name} {client_version}"
                    elif ban_type == 'client':
                        ban_info = f"Client {client_name} (Entirely)"
                    
                    response += f"• {ban_info} - by {banned_by}\n"
                    response += f"  Reason: {reason} - at {banned_at}\n\n"
            
            return response
                
        except Exception as e:
            return self._get_message(f"❌ Failed to show banned versions: {str(e)}", 
                                   f"❌ فشل عرض الإصدارات المحظورة: {str(e)}", lang)

    # ████████ معلومات العميل الحقيقية ████████

    async def get_client_info_real(self, type, room, requester_nick, args, lang='en'):
        """الحصول على معلومات عميل مفصلة - تنفيذ حقيقي"""
        if len(args) < 1:
            target_nick = requester_nick
        else:
            target_nick = args[0]
        
        try:
            client_info = await self.get_real_client_info(room, target_nick)
            if client_info:
                if lang == 'ar':
                    response = f"🖥️ **معلومات مفصلة لـ {target_nick}:**\n"
                    response += f"• العميل: {client_info['name']}\n"
                    response += f"• الإصدار: {client_info['version']}\n"
                    response += f"• نظام التشغيل: {client_info['os']}\n"
                    response += f"• الـ Resource: {client_info['resource']}\n"
                    response += f"• JID: {client_info['jid']}\n"
                else:
                    response = f"🖥️ **Detailed info for {target_nick}:**\n"
                    response += f"• Client: {client_info['name']}\n"
                    response += f"• Version: {client_info['version']}\n"
                    response += f"• OS: {client_info['os']}\n"
                    response += f"• Resource: {client_info['resource']}\n"
                    response += f"• JID: {client_info['jid']}\n"
                
                # التحقق إذا كان محظوراً
                is_banned = await self.check_if_banned(room, client_info)
                if is_banned:
                    if lang == 'ar':
                        response += "• ⚠️ **هذا العميل/الإصدار محظور**\n"
                    else:
                        response += "• ⚠️ **This client/version is banned**\n"
                
                return response
            else:
                return self._get_message(f"❌ No client information for {target_nick}", 
                                       f"❌ لا توجد معلومات عميل لـ {target_nick}", lang)
            
        except Exception as e:
            return self._get_message(f"❌ Failed to get client info: {str(e)}", 
                                   f"❌ فشل الحصول على معلومات العميل: {str(e)}", lang)

    async def check_if_banned(self, room, client_info):
        """التحقق إذا كان العميل أو الإصدار محظوراً"""
        try:
            cursor = self.bot.db.connection.cursor()
            
            # التحقق من حظر العميل بالكامل
            cursor.execute('''
                SELECT 1 FROM banned_clients 
                WHERE room = ? AND client_name = ? AND ban_type = 'client'
            ''', (room, client_info['name']))
            
            if cursor.fetchone():
                return True
            
            # التحقق من حظر الإصدار المحدد
            cursor.execute('''
                SELECT 1 FROM banned_clients 
                WHERE room = ? AND client_version = ? AND (client_name = ? OR client_name = 'ANY')
            ''', (room, client_info['version'], client_info['name']))
            
            return cursor.fetchone() is not None
            
        except Exception as e:
            print(f"❌ فشل التحقق من الحظر: {e}")
            return False

    async def list_clients_real(self, type, room, user_nick, lang='en'):
        """عرض جميع العملاء في الغرفة - تنفيذ حقيقي"""
        try:
            if room not in self.user_client_cache or not self.user_client_cache[room]:
                return self._get_message("ℹ️ No client information in room cache", 
                                       "ℹ️ لا توجد معلومات عملاء في التخزين المؤقت للغرفة", lang)
            
            clients_summary = {}
            for nick, client_info in self.user_client_cache[room].items():
                client_key = f"{client_info['name']} {client_info['version']}"
                if client_key not in clients_summary:
                    clients_summary[client_key] = []
                clients_summary[client_key].append(nick)
            
            if lang == 'ar':
                response = "📊 **العملاء في هذه الغرفة:**\n"
                for client, users in clients_summary.items():
                    response += f"• {client}: {', '.join(users)}\n"
            else:
                response = "📊 **Clients in this room:**\n"
                for client, users in clients_summary.items():
                    response += f"• {client}: {', '.join(users)}\n"
            
            return response
            
        except Exception as e:
            return self._get_message(f"❌ Failed to list clients: {str(e)}", 
                                   f"❌ فشل عرض قائمة العملاء: {str(e)}", lang)

    # ████████ معالجة الحضور الحقيقية ████████

    async def handle_user_join(self, presence):
        """معالجة دخول المستخدم للغرفة - جمع معلومات العميل الحقيقية"""
        if presence['muc']['nick'] == self.bot.nick:
            return
        
        user_nick = presence['muc']['nick']
        user_jid = str(presence['from'])
        room = presence['from'].bare
        
        # استخراج معلومات العميل الحقيقية من presence
        client_info = self.extract_client_from_real_presence(presence)
        if client_info:
            if room not in self.user_client_cache:
                self.user_client_cache[room] = {}
            self.user_client_cache[room][user_nick] = client_info
            
            # التحقق من الإصدارات المحظورة
            await self.check_and_kick_banned_client(room, user_nick, client_info)
            
            print(f"🔍 تم كشف عميل حقيقي لـ {user_nick}: {client_info['name']} {client_info['version']}")

    def extract_client_from_real_presence(self, presence):
        """استخراج معلومات العميل الحقيقية من presence"""
        try:
            user_jid = str(presence['from'])
            user_nick = presence['muc']['nick']
            
            # استخراج الـ resource من JID الكامل
            resource = user_jid.split('/')[1] if '/' in user_jid else 'default'
            
            client_info = self.analyze_real_client_info(user_jid, resource)
            
            # إضافة معلومات إضافية من presence إن وجدت
            caps_info = self.extract_caps_from_presence(presence)
            if caps_info and caps_info['name'] != 'Unknown':
                client_info.update(caps_info)
            
            return client_info
            
        except Exception as e:
            print(f"❌ فشل استخراج معلومات العميل من presence: {e}")
            return None

    def extract_caps_from_presence(self, presence):
        """استخراج معلومات الإمكانيات (XEP-0115) من presence"""
        try:
            caps_elem = presence.xml.find('{http://jabber.org/protocol/caps}c')
            if caps_elem is not None:
                node = caps_elem.get('node', '')
                ver = caps_elem.get('ver', '')
                
                # خريطة العملاء المعروفة
                client_map = {
                    'http://conversations.im': 'Conversations',
                    'http://gajim.org': 'Gajim',
                    'https://dino.im': 'Dino',
                    'http://monal.im': 'Monal',
                    'http://pidgin.im': 'Pidgin',
                    'http://www.igniterealtime.org/projects/spark': 'Spark',
                    'http://psi-im.org': 'Psi+'
                }
                
                for client_node, client_name in client_map.items():
                    if client_node in node:
                        return {
                            "name": client_name,
                            "version": ver[:8] if ver else "Unknown",
                            "method": "Caps"
                        }
            
            return None
            
        except Exception:
            return None

    async def check_and_kick_banned_client(self, room, nick, client_info):
        """التحقق من العميل المحظور وطرد المستخدم إذا لزم الأمر"""
        try:
            is_banned = await self.check_if_banned(room, client_info)
            if is_banned:
                reason = f"عميل محظور: {client_info['name']} {client_info['version']}"
                await self.kick_user(room, nick, reason)
                print(f"🚫 تم طرد {nick} بسبب استخدام عميل محظور: {reason}")
                
        except Exception as e:
            print(f"❌ فشل التحقق من العميل المحظور: {e}")

    async def handle_user_leave(self, presence):
        """معالجة مغادرة المستخدم للغرفة - التنظيف"""
        if presence['muc']['nick'] == self.bot.nick:
            return
        
        user_nick = presence['muc']['nick']
        room = presence['from'].bare
        
        # تنظيف بيانات المستخدم
        if room in self.user_client_cache and user_nick in self.user_client_cache[room]:
            del self.user_client_cache[room][user_nick]

    async def handle_presence(self, presence):
        """معالجة تحديثات الحضور لكشف العميل الحقيقي"""
        try:
            if presence['type'] == 'available' and presence['muc']:
                user_nick = presence['muc']['nick']
                room = presence['from'].bare
                
                if user_nick != self.bot.nick:
                    # تحديث معلومات العميل
                    client_info = self.extract_client_from_real_presence(presence)
                    if client_info:
                        if room not in self.user_client_cache:
                            self.user_client_cache[room] = {}
                        self.user_client_cache[room][user_nick] = client_info
        except Exception as e:
            print(f"❌ فشل معالجة presence: {e}")

    # ████████ إدارة إعدادات الرسائل الخاصة ████████

    async def manage_pm_settings_async(self, type, room, user_nick, action, text, lang='en'):
        """إدارة إعدادات الرسائل الخاصة للغرفة"""
        try:
            user_jid = await self.get_user_jid_from_nick(room, user_nick)
            if not user_jid:
                return self._get_message("❌ Could not determine user identity", 
                                       "❌ تعذر تحديد هوية المستخدم", lang)
            
            # التحقق من الصلاحيات للإجراءات التي تتطلب صلاحية
            if action in ['enable', 'disable']:
                if not await self.has_moderator_privileges_async(user_jid, user_nick, room):
                    return self._get_message("❌ You need at least moderator privileges to manage private messages", 
                                           "❌ تحتاج إلى صلاحية مشرف على الأقل لإدارة الرسائل الخاصة", lang)
            
            if action == 'enable':
                success = await self.enable_pm_for_room(room, user_nick)
                if lang == 'ar':
                    return "✅ تم تفعيل الرسائل الخاصة لهذه الغرفة" if success else "❌ فشل تفعيل الرسائل الخاصة"
                else:
                    return "✅ Private messages enabled for this room" if success else "❌ Failed to enable private messages"
            
            elif action == 'disable':
                success = await self.disable_pm_for_room(room, user_nick)
                if lang == 'ar':
                    return "🔒 تم تعطيل الرسائل الخاصة لهذه الغرفة" if success else "❌ فشل تعطيل الرسائل الخاصة"
                else:
                    return "🔒 Private messages disabled for this room" if success else "❌ Failed to disable private messages"
            
            elif action == 'status':
                current_setting = await self.get_pm_setting_for_room(room)
                if lang == 'ar':
                    status = "مفعّلة" if current_setting else "معطّلة"
                    return f"📩 الرسائل الخاصة حالياً {status} في هذه الغرفة"
                else:
                    status = "enabled" if current_setting else "disabled"
                    return f"📩 Private messages are currently {status} in this room"
            
        except Exception as e:
            return self._get_message(f"❌ Failed to manage PM settings: {str(e)}", 
                                   f"❌ فشل إدارة إعدادات الرسائل الخاصة: {str(e)}", lang)

    async def enable_pm_for_room(self, room, by_user):
        """تفعيل الرسائل الخاصة للغرفة"""
        try:
            cursor = self.bot.db.connection.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO pm_settings (room, pm_enabled, updated_by, updated_at)
                VALUES (?, 1, ?, CURRENT_TIMESTAMP)
            ''', (room, by_user))
            self.bot.db.connection.commit()
            
            self.pm_settings[room] = True
            return True
        except Exception as e:
            print(f"❌ Failed to enable PM for room: {e}")
            return False

    async def disable_pm_for_room(self, room, by_user):
        """تعطيل الرسائل الخاصة للغرفة"""
        try:
            cursor = self.bot.db.connection.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO pm_settings (room, pm_enabled, updated_by, updated_at)
                VALUES (?, 0, ?, CURRENT_TIMESTAMP)
            ''', (room, by_user))
            self.bot.db.connection.commit()
            
            self.pm_settings[room] = False
            return True
        except Exception as e:
            print(f"❌ Failed to disable PM for room: {e}")
            return False

    async def get_pm_setting_for_room(self, room):
        """الحصول على إعداد الرسائل الخاصة للغرفة"""
        try:
            if room in self.pm_settings:
                return self.pm_settings[room]
            
            cursor = self.bot.db.connection.cursor()
            cursor.execute('SELECT pm_enabled FROM pm_settings WHERE room = ?', (room,))
            result = cursor.fetchone()
            
            if result:
                self.pm_settings[room] = bool(result[0])
                return self.pm_settings[room]
            else:
                # الإعداد الافتراضي
                self.pm_settings[room] = self.default_pm_enabled
                return self.default_pm_enabled
                
        except Exception as e:
            print(f"❌ Failed to get PM setting for room: {e}")
            return self.default_pm_enabled

    # ████████ دوال مساعدة ████████

    async def get_user_jid_from_nick(self, room, nick):
        """الحصول على JID المستخدم من اسمه المستعار"""
        try:
            # البحث في megabase أولاً
            for user in self.bot.megabase:
                if user[0] == room and user[1] == nick:
                    return str(user[4])
            
            # البحث في roster كخيار بديل
            try:
                roster = self.bot.plugin['xep_0045'].get_roster(room)
                if nick in roster:
                    return roster[nick].get('jid', '')
            except:
                pass
            
            return ''
        except Exception as e:
            print(f"❌ فشل الحصول على JID: {e}")
            return ''

# دالة إعداد البلجن
def setup(bot):
    plugin = IQPlugin()
    return plugin.setup(bot)