#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import slixmpp
import asyncio
import os
import importlib
import sys
import time
import hashlib
import urllib.parse
import urllib.request
import html.entities
import re
import html
import datetime
from pathlib import Path
from enum import Enum
from typing import Dict, List, Tuple, Any, Optional
import sqlite3
import threading
import importlib.util
import logging
import subprocess

# استيراد config.py المحدث
try:
    import config
    print("✅ تم تحميل config.py بنجاح")
except ImportError as e:
    print(f"❌ فشل تحميل config.py: {e}")
    sys.exit(1)

# إعداد التسجيل
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('MUCBot')

class AccessLevel(Enum):
    IGNORED = -1
    MINIMAL = 0
    VISITOR_NONE = 1
    VISITOR_MEMBER = 2
    PARTICIPANT_NONE = 3
    PARTICIPANT_MEMBER = 4
    MODERATOR_NONE = 5
    MODERATOR_MEMBER = 6
    MODERATOR_ADMIN = 7
    MODERATOR_OWNER = 8
    BOT_OWNER = 9

# تعريف قاموس المستويات
levl = {
    'visitor|none': 1,
    'visitor|member': 2,
    'participant|none': 3,
    'participant|member': 4,
    'moderator|none': 5,
    'moderator|member': 6,
    'moderator|admin': 7,
    'moderator|owner': 8
}

class ConfigManager:
    """Manage bot configuration from config.py"""
    def __init__(self):
        self.config = self.load_config()

    def load_config(self):
        """Load configuration from config.py"""
        try:
            # استخدام الإعدادات من config.py
            config_dict = {
                'bot': {
                    'jid': config.BOT_CONFIG['jid'],
                    'password': config.BOT_CONFIG['password'],
                    'nick': config.BOT_CONFIG['nick'],
                    'plugins_dir': config.FILE_PATHS['plugins_dir']
                },
                'database': {
                    'type': 'sqlite3',
                    'path': os.path.join(config.FILE_PATHS['data_dir'], 'bot.db')
                },
                'rooms': {
                    'main_room': config.BOT_CONFIG['room']
                },
                'access_control': {
                    'bot_owner_jid': config.BOT_CONFIG['admin_jids'][0] if config.BOT_CONFIG['admin_jids'] else ''
                },
                'settings': {
                    'auto_reconnect': 'true',
                    'reconnect_attempts': '5',
                    'reconnect_delay': '5',
                    'log_level': 'INFO',
                    'message_limit': str(config.FILTER_CONFIG.get('max_message_length', 4096))
                }
            }
            
            # التحقق من الإعدادات الأساسية
            if (config_dict['bot']['jid'] == 'bot@example.com' or 
                config_dict['bot']['password'] == 'password'):
                print("❌ يرجى تكوين إعدادات البوت في config.py")
                print("📝 قم بتعديل BOT_CONFIG في config.py بإعداداتك الحقيقية")
                sys.exit(1)
                
            print("✅ تم تحميل الإعدادات من config.py بنجاح")
            return config_dict
            
        except Exception as e:
            print(f"❌ خطأ في تحميل الإعدادات من config.py: {e}")
            sys.exit(1)

class DatabaseManager:
    """Manage database operations"""
    def __init__(self, config_manager):
        self.config = config_manager.config
        self.db_type = self.config['database'].get('type', 'sqlite3')
        self.connection = None
        self.connect()
        self.init_database()

    def connect(self):
        """Connect to database"""
        if self.db_type == 'sqlite3':
            db_path = self.config['database'].get('path', 'bot.db')
            # التأكد من وجود المجلد
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            self.connection = sqlite3.connect(db_path, check_same_thread=False)
            self.connection.row_factory = sqlite3.Row

    def init_database(self):
        """Initialize database tables"""
        cursor = self.connection.cursor()
        
        # Conference table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conference (
                room TEXT PRIMARY KEY,
                password TEXT
            )
        ''')
        # Bot owners table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bot_owner (
                jid TEXT PRIMARY KEY
            )
        ''')
        # Ignore list table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bot_ignore (
                pattern TEXT PRIMARY KEY
            )
        ''')
        # Aliases table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alias (
                room TEXT,
                match TEXT,
                cmd TEXT,
                PRIMARY KEY (room, match)
            )
        ''')
        # RSS feeds table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS feed (
                url TEXT,
                timetype TEXT,
                mode TEXT,
                last_check INTEGER,
                room TEXT,
                hash TEXT,
                changed TEXT,
                PRIMARY KEY (room, url)
            )
        ''')
        # Temporary bans table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tmp_ban (
                room TEXT,
                jid TEXT,
                time INTEGER,
                PRIMARY KEY (room, jid)
            )
        ''')
        # Disabled commands table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS commonoff (
                room TEXT,
                cmd TEXT,
                PRIMARY KEY (room, cmd)
            )
        ''')
        # Age tracking table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS age (
                room TEXT,
                jid TEXT,
                nick TEXT,
                join_time INTEGER,
                online_time INTEGER,
                status INTEGER,
                message TEXT,
                status_text TEXT,
                search_nick TEXT,
                PRIMARY KEY (room, jid, nick)
            )
        ''')
        
        # التحقق من وجود مالك وإضافة المالك الافتراضي إذا لم يكن موجوداً
        self.ensure_bot_owner()
        
        self.connection.commit()

    def ensure_bot_owner(self):
        """التحقق من وجود مالك وإضافة المالك الافتراضي إذا لم يكن موجوداً"""
        try:
            # جلب المالك الحاليين
            own = self.fetchall('select * from bot_owner;')
            
            # إذا لم يكن هناك مالك، أضف المالك الافتراضي من الإعدادات
            if not own:
                bot_owner_jid = self.config['access_control'].get('bot_owner_jid', '').lower()
                if bot_owner_jid and bot_owner_jid != 'admin@example.com':
                    # تنظيف JID من أي مورد قبل الإضافة
                    clean_jid = bot_owner_jid.split('/')[0]
                    self.execute('insert into bot_owner values (?)', (clean_jid,))
                    print(f"✅ Added default bot owner: {clean_jid}")
                else:
                    print("⚠️ No valid bot owner JID configured. Please set admin_jids in config.py")
            else:
                print(f"✅ Found {len(own)} bot owner(s) in database")
                for owner in own:
                    print(f"   - {owner[0]}")
                
        except Exception as e:
            print(f"❌ Error ensuring bot owner: {e}")

    def execute(self, query, params=()):
        """Execute a query"""
        cursor = self.connection.cursor()
        cursor.execute(query, params)
        return cursor

    def fetchone(self, query, params=()):
        """Fetch one row"""
        cursor = self.execute(query, params)
        return cursor.fetchone()

    def fetchall(self, query, params=()):
        """Fetch all rows"""
        cursor = self.execute(query, params)
        return cursor.fetchall()

    def commit(self):
        """Commit changes"""
        self.connection.commit()

def clean_jid(jid):
    """تنظيف JID من المورد (Resource)"""
    if not jid:
        return ""
    
    # تحويل JID إلى نص إذا كان كائن
    if hasattr(jid, 'bare'):
        # إذا كان كائن JID، استخدم الخاصية bare للحصول على JID بدون مورد
        jid_str = jid.bare
    elif hasattr(jid, 'split'):
        # إذا كان نصاً، استخدمه مباشرة
        jid_str = str(jid)
    else:
        jid_str = str(jid)
    
    return jid_str.split('/')[0].lower()

def get_room(jid):
    """استخراج جزء الغرفة من JID"""
    if not jid:
        return ""
    if '@conference.' in jid:
        return jid.split('/')[0]
    return jid

async def get_muc_affiliation(bot, room_jid, user_jid):
    """
    جلب صلاحية العضو في غرفة MUC عبر IQ (XEP-0045)
    """
    try:
        result = await bot.plugin['xep_0045'].get_affiliations(room_jid)
        print(f"Affiliations in room {room_jid}: {result}")
        affiliation = result.get(user_jid, 'none')
        print(f"{user_jid} affiliation in {room_jid} = {affiliation}")
        return affiliation
    except Exception as e:
        print(f"❌ Error in get_muc_affiliation: {e}")
        return 'none'

class SimpleAccessControl:
    """نظام صلاحيات مبسط يعتمد على المنطق المطلوب فقط"""
    
    def __init__(self, config_manager, database_manager, bot_instance):
        self.config = config_manager.config
        self.db = database_manager
        self.bot = bot_instance

    def is_owner(self, jid):
        """التحقق مما إذا كان JID مالكاً للبوت - التعامل مع المورد بشكل صحيح"""
        try:
            if not jid or jid == 'None':
                return False
                
            # تنظيف JID من أي موارد (/resource)
            clean_jid_value = clean_jid(jid)
            
            print(f"🔍 Checking owner for: '{jid}' -> clean: '{clean_jid_value}'")
            
            # التحقق من JID مباشرة
            result = self.db.fetchone('select * from bot_owner where jid=?', (clean_jid_value,))
            is_owner_result = result is not None
            
            print(f"🔍 Owner check result: {is_owner_result}")
            return is_owner_result
            
        except Exception as e:
            print(f"❌ Error in is_owner: {e}")
            return False

    def get_level(self, cjid, cnick):
        """
        تحديد مستوى الوصول حسب المنطق المطلوب
        """
        try:
            access_mode = -2
            jid = 'None'
            found_in_megabase = False
            
            # البحث في megabase فقط إذا كان cjid هو غرفة
            if cjid and '@conference.' in cjid:
                for base in getattr(self.bot, 'megabase', []):
                    if base[1] == cnick and base[0].lower() == cjid.lower():
                        jid = base[4]  # هذا هو JID المستخدم الحقيقي
                        j_affl = base[3]
                        
                        # تنظيف JID إذا كان كائن
                        if hasattr(jid, 'bare'):
                            jid = jid.bare
                        
                        # تحديد الدور بناءً على الصلاحية
                        if j_affl in ['admin','owner']: 
                            j_role = 'moderator'
                        else: 
                            j_role = base[2]
                        
                        # تحديد مستوى الوصول من القاموس
                        role_affl_key = f'{j_role}|{j_affl}'
                        if role_affl_key in levl:
                            access_mode = levl[role_affl_key]
                        found_in_megabase = True
                        break
            
            # إذا لم يتم العثور في megabase (رسائل خاصة أو مستخدم غير موجود في الغرفة)
            if not found_in_megabase:
                # في الرسائل الخاصة، نستخدم cjid مباشرة كـ JID
                jid = cjid
                # التحقق مباشرة إذا كان المالك
                if self.is_owner(jid):
                    access_mode = 9
                else:
                    access_mode = -2
            
            # التحقق من القائمة السوداء
            if jid != 'None':
                patterns = self.db.fetchall('SELECT pattern FROM bot_ignore')
                if patterns:
                    jid_lower = clean_jid(jid)
                    for pattern in patterns:
                        pattern_lower = pattern[0].lower()
                        if '*' in pattern_lower:
                            regex_pattern = pattern_lower.replace('*', '.*').replace('?', '.')
                            if re.match(regex_pattern, jid_lower):
                                access_mode = -1
                                break
                        else:
                            if jid_lower == pattern_lower:
                                access_mode = -1
                                break
            
            # التحقق من مالك البوت - استخدام JID الحقيقي
            if jid != 'None' and self.is_owner(jid):
                access_mode = 9
                
            print(f"🔍 get_level result: access_mode={access_mode}, jid={jid}, found_in_megabase={found_in_megabase}")
            return (access_mode, jid)
            
        except Exception as e:
            print(f"❌ Error in get_level: {e}")
            return (-2, 'None')

    def get_user_access_level(self, room, user_jid, user_nick):
        """الحصول على مستوى الوصول باستخدام المنطق المبسط"""
        try:
            # في الرسائل الخاصة، room يكون JID المستخدم نفسه
            # في غرف الدردشة، room يكون عنوان الغرفة
            
            # تحديد ما إذا كنا في رسالة خاصة أو جماعية
            is_private = room and '@conference.' not in room
            
            if is_private:
                # في الرسائل الخاصة، نستخدم user_jid مباشرة للتحقق من المالك
                if self.is_owner(user_jid):
                    return AccessLevel.BOT_OWNER
                else:
                    return AccessLevel.MINIMAL
            else:
                # في الغرف، نستخدم النظام العادي
                access_mode, found_jid = self.get_level(room, user_nick)
                
                if access_mode == 9:
                    return AccessLevel.BOT_OWNER
                elif access_mode == -1:
                    return AccessLevel.IGNORED
                elif access_mode >= 0:
                    try:
                        return AccessLevel(access_mode)
                    except ValueError:
                        return AccessLevel.MINIMAL
                else:
                    return AccessLevel.MINIMAL
                    
        except Exception as e:
            print(f"❌ Error in get_user_access_level: {e}")
            return AccessLevel.MINIMAL

    async def get_user_access_level_async(self, room, user_jid, user_nick):
        """الإصدار غير المتزامن"""
        try:
            return self.get_user_access_level(room, user_jid, user_nick)
        except Exception as e:
            print(f"❌ Error in async access level: {e}")
            return AccessLevel.MINIMAL

    def can_execute_command(self, command_level, user_level):
        """التحقق من إمكانية تنفيذ الأمر"""
        return user_level.value >= command_level.value

class PluginManager:
    """Dynamic plugin loader for MUC bot"""
    def __init__(self, bot_instance, plugins_dir="plugins"):
        self.bot = bot_instance
        self.plugins_dir = Path(plugins_dir)
        self.loaded_plugins = {}
        self.commands = []

    def load_plugins(self):
        """تحميل جميع الملحقات"""
        if not self.plugins_dir.exists():
            print(f"⚠️  مجلد الملحقات '{self.plugins_dir}' غير موجود")
            return
        print(f"🔧 جارٍ تحميل الملحقات من '{self.plugins_dir}'...")
        if str(self.plugins_dir) not in sys.path:
            sys.path.insert(0, str(self.plugins_dir))
        plugin_files = [f for f in self.plugins_dir.glob("*.py") 
                        if f.name != "__init__.py" and not f.name.startswith("_")]
        if not plugin_files:
            print("ℹ️  لم يتم العثور على ملحقات في المجلد")
            return
        for plugin_file in plugin_files:
            plugin_name = plugin_file.stem
            try:
                print(f"🔄 جارٍ تحميل الملحق: {plugin_name}")
                spec = importlib.util.spec_from_file_location(plugin_name, plugin_file)
                plugin_module = importlib.util.module_from_spec(spec)
                sys.modules[plugin_name] = plugin_module
                spec.loader.exec_module(plugin_module)
                commands_loaded = 0
                plugin_info = None
                if hasattr(plugin_module, 'setup'):
                    try:
                        plugin_info = plugin_module.setup(self.bot)
                        print(f"✅ تم تحميل {plugin_name} باستخدام setup()")
                    except Exception as e:
                        print(f"❌ فشل setup() لـ {plugin_name}: {e}")
                        plugin_info = None
                if plugin_info is None and hasattr(plugin_module, 'initialize'):
                    try:
                        plugin_info = plugin_module.initialize(self.bot)
                        print(f"✅ تم تحميل {plugin_name} باستخدام initialize()")
                    except Exception as e:
                        print(f"❌ فشل initialize() لـ {plugin_name}: {e}")
                        plugin_info = None
                if plugin_info is None and hasattr(plugin_module, 'commands'):
                    commands_list = plugin_module.commands
                    if isinstance(commands_list, list):
                        plugin_info = {
                            "name": getattr(plugin_module, 'name', plugin_name),
                            "version": getattr(plugin_module, 'version', '1.0'),
                            "description": getattr(plugin_module, 'description', 'No description'),
                            "commands": commands_list
                        }
                        print(f"✅ تم تحميل {plugin_name} من commands مباشرة")
                if plugin_info and 'commands' in plugin_info:
                    for command in plugin_info['commands']:
                        if self._is_valid_command(command):
                            if len(command) == 3:
                                command = command + (0, 'No description')
                            elif len(command) == 4:
                                command = command + ('No description',)
                            self.commands.append(tuple(command))
                            commands_loaded += 1
                    self.loaded_plugins[plugin_name] = plugin_module
                    print(f"✅ تم تحميل الملحق: {plugin_name} ({commands_loaded} أوامر)")
            except Exception as e:
                print(f"❌ فشل تحميل الملحق {plugin_name}: {e}")
        print(f"📊 إجمالي الأوامر المحملة: {len(self.commands)}")

    def _is_valid_command(self, command):
        if not isinstance(command, (list, tuple)) or len(command) < 3:
            return False
        if not isinstance(command[0], (int, AccessLevel)):
            return False
        if not isinstance(command[1], str):
            return False
        if not callable(command[2]):
            return False
        return True

class UtilityFunctions:
    """Utility functions for bot operations"""
    @staticmethod
    def get_size_human(size_bytes):
        if size_bytes < 1024:
            return f"{size_bytes}b"
        for unit in ['KB', 'MB', 'GB']:
            size_bytes /= 1024.0
            if size_bytes < 1024:
                return f"{size_bytes:.2f}{unit}"
        return f"{size_bytes:.2f}TB"
    
    @staticmethod
    def un_unix(seconds):
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        minutes = (seconds % 3600) // 60
        seconds = seconds % 60
        parts = []
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0:
            parts.append(f"{hours}h")
        if minutes > 0:
            parts.append(f"{minutes}m")
        if seconds > 0 or not parts:
            parts.append(f"{seconds}s")
        return " ".join(parts)

class FullFeaturedMUCBot(slixmpp.ClientXMPP):
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.config = config_manager.config
        
        # استخدام الإعدادات من config.py
        jid = self.config['bot']['jid']
        password = self.config['bot']['password']
        
        if jid == 'bot@example.com' or password == 'password':
            print("❌ يرجى تكوين إعدادات البوت في config.py")
            print("📝 قم بتعديل BOT_CONFIG في config.py بإعداداتك الحقيقية")
            raise ValueError("Bot credentials not configured")
            
        super().__init__(jid, password)
        
        self.nick = self.config['bot']['nick']
        self.room = self.config['rooms']['main_room']
        self.plugins_dir = self.config['bot'].get('plugins_dir', 'plugins')
        self.message_limit = int(self.config['settings'].get('message_limit', '4096'))
        
        # ✅ إضافة السمات المفقودة - نظام اللغة
        self.default_language = 'ar'  # اللغة الافتراضية (العربية)
        self.supported_languages = ['ar', 'en']  # اللغات المدعومة
        self.user_languages = {}  # تخزين تفضيلات اللغة للمستخدمين
        
        self.start_time = time.time()
        self.megabase = []
        self.muc_users_info = {}
        self.ddos_ignore = {}
        self.users_locale = {}
        self.last_logs_store = []
        self.db = DatabaseManager(config_manager)
        self.access_control = SimpleAccessControl(config_manager, self.db, self)
        self.utils = UtilityFunctions()
        self.plugin_manager = PluginManager(self, self.plugins_dir)
        self.register_core_handlers()
        self.register_all_plugins()
        self.plugin_manager.load_plugins()
        
        # إضافة الأوامر الأساسية بعد تحميل الملحقات
        self.plugin_manager.commands.extend(CORE_COMMANDS_EN)
        self.plugin_manager.commands.extend(CORE_COMMANDS_AR)
        
        global _bot_instance
        _bot_instance = self
        print("✅ Bot instance created successfully")

    def get_user_language(self, jid, nick=None):
        """
        الحصول على لغة المستخدم المفضلة
        """
        try:
            # محاولة الحصول من التخزين المؤقت
            if jid in self.user_languages:
                return self.user_languages[jid]
            
            # استخدام اللغة الافتراضية
            return self.default_language
        except Exception as e:
            print(f"❌ Error in get_user_language: {e}")
            return self.default_language

    def set_user_language(self, jid, language):
        """
        تعيين لغة المستخدم المفضلة
        """
        try:
            if language in self.supported_languages:
                self.user_languages[jid] = language
                return True
            return False
        except Exception as e:
            print(f"❌ Error in set_user_language: {e}")
            return False

    def get_text(self, key, language=None, jid=None, nick=None):
        """
        وظيفة مساعدة للحصول على النص المترجم
        """
        try:
            # تحديد اللغة
            if language:
                lang = language
            elif jid:
                lang = self.get_user_language(jid, nick)
            else:
                lang = self.default_language
            
            # القاموس للنصوص المترجمة
            translations = {
                'welcome': {
                    'ar': 'مرحباً! أنا بوت الدردشة المتقدم.',
                    'en': 'Welcome! I am the Advanced MUC Bot.'
                },
                'help': {
                    'ar': 'اكتب !مساعدة لعرض الأوامر المتاحة.',
                    'en': 'Type !help to see available commands.'
                },
                'error': {
                    'ar': '❌ حدث خطأ.',
                    'en': '❌ An error occurred.'
                },
                'no_permission': {
                    'ar': '❌ ليس لديك الصلاحية لهذا الأمر.',
                    'en': '❌ You do not have permission for this command.'
                }
            }
            
            # إرجاع النص المترجم أو النص الافتراضي
            if key in translations and lang in translations[key]:
                return translations[key][lang]
            elif key in translations and self.default_language in translations[key]:
                return translations[key][self.default_language]
            else:
                return f"[{key}]"  # إرجاع مفتاح النص إذا لم يتم العثور على ترجمة
                
        except Exception as e:
            print(f"❌ Error in get_text: {e}")
            return f"[{key}]"

    def muc_online(self, presence):
        """تحديث معلومات المستخدم عند دخول الغرفة"""
        if presence['muc']['nick'] != self.nick:
            user_jid = presence['from'].bare
            user_nick = presence['muc']['nick']
            affiliation = presence['muc']['affiliation']
            role = presence['muc']['role']
            
            # الحصول على JID المستخدم الحقيقي من بيانات MUC
            user_real_jid = presence['muc'].get('jid', user_jid)
            
            # تحديث المعلومات في megabase
            self.megabase.append([
                self.room, user_nick, role, affiliation, user_real_jid
            ])
            
            # تحديث المعلومات في muc_users_info
            self.muc_users_info[user_nick] = {
                'affiliation': affiliation,
                'role': role,
                'jid': user_real_jid
            }
            
            # تحديد مستوى الصلاحية فور دخول المستخدم
            access_level = self.access_control.get_user_access_level(
                self.room, user_real_jid, user_nick
            )
            
            print(f"✅ {user_nick} joined the room - {role}/{affiliation} - Access: {access_level.name} - Real JID: {user_real_jid}")

    def muc_offline(self, presence):
        if presence['muc']['nick'] != self.nick:
            user_nick = presence['muc']['nick']
            if user_nick in self.muc_users_info:
                del self.muc_users_info[user_nick]
            self.megabase = [user for user in self.megabase if not (
                user[0] == self.room and user[1] == user_nick
            )]
            print(f"👋 {user_nick} left the room")

    async def connect_and_start(self):
        try:
            print("🔗 Connecting to XMPP server...")
            # استخدام الإعدادات من config.py مباشرة
            server = config.BOT_CONFIG.get('server', None)
            port = config.BOT_CONFIG.get('port', 5222)
            
            if server:
                self.connect(address=(server, port))
            else:
                self.connect()
            print("✅ Connected to XMPP server successfully")
            return True
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False

    def register_core_handlers(self):
        self.add_event_handler("session_start", self._wrap_async_handler(self.start))
        self.add_event_handler("connected", self._wrap_sync_handler(self.connected))
        self.add_event_handler("disconnected", self._wrap_sync_handler(self.disconnected))
        self.add_event_handler("groupchat_message", self._wrap_async_handler(self.muc_message))
        self.add_event_handler("message", self._wrap_async_handler(self.private_message))
        self.add_event_handler("presence", self._wrap_sync_handler(self.handle_presence))
        self.add_event_handler("presence_subscribe", self._wrap_sync_handler(self.handle_subscribe))
        self.add_event_handler("muc_invite", self._wrap_sync_handler(self.muc_invite))
        self.add_event_handler("muc::%s::got_online" % self.room, self._wrap_sync_handler(self.muc_online))
        self.add_event_handler("muc::%s::got_offline" % self.room, self._wrap_sync_handler(self.muc_offline))
        self.add_event_handler("muc::%s::subject" % self.room, self._wrap_sync_handler(self.muc_subject_changed))

    def _wrap_async_handler(self, async_func):
        def wrapper(event):
            asyncio.create_task(async_func(event))
        return wrapper

    def _wrap_sync_handler(self, sync_func):
        def wrapper(event):
            try:
                sync_func(event)
            except Exception as e:
                print(f"❌ Error in event handler: {e}")
        return wrapper

    def register_all_plugins(self):
        essential_plugins = [
            'xep_0030', 'xep_0004', 'xep_0060', 'xep_0045', 'xep_0085',
            'xep_0092', 'xep_0115', 'xep_0184', 'xep_0199', 'xep_0203', 'xep_0249'
        ]
        for plugin in essential_plugins:
            try:
                self.register_plugin(plugin)
                print(f"✅ Loaded XEP: {plugin}")
            except Exception as e:
                print(f"⚠️  Failed to load {plugin}: {e}")

    async def start(self, event):
        try:
            print("🚀 Starting Advanced MUC Bot...")
            self.send_presence()
            await self.get_roster()
            self['xep_0092'].software_name = 'Advanced MUC Bot'
            self['xep_0092'].software_version = '3.0'
            self['xep_0092'].software_os = sys.platform
            
            room_password = self.get_room_password(self.room)
            self.plugin['xep_0045'].join_muc(self.room, self.nick, password=room_password)
            
            await asyncio.sleep(2)
            
            print(f"✅ Bot '{self.nick}' successfully joined room '{self.room}'")
            print(f"✅ Loaded {len(self.plugin_manager.commands)} commands")
            print("🤖 Bot is ready! Type !help or !مساعدة for commands")
        except Exception as e:
            print(f"❌ Error in session start: {e}")

    def get_room_password(self, room):
        result = self.db.fetchone('SELECT password FROM conference WHERE room = ?', (room,))
        return result[0] if result else None

    async def muc_message(self, msg):
        """معالجة رسائل الغرفة"""
        try:
            if msg['mucnick'] != self.nick and msg['type'] == 'groupchat':
                user_jid = msg['from'].bare
                user_nick = msg['mucnick']
                message_body = msg['body']
                
                # البحث عن JID الحقيقي للمستخدم في megabase
                user_real_jid = user_jid
                for user in self.megabase:
                    if user[0] == self.room and user[1] == user_nick:
                        user_real_jid = user[4]
                        break
                
                # تحديد مستوى الصلاحية
                access_level = self.access_control.get_user_access_level(
                    self.room, user_real_jid, user_nick
                )
                print(f"💬 {user_nick} [{access_level.name}]: {message_body}")
                
                if message_body.startswith('!'):
                    await self.process_command(msg, access_level)
        except Exception as e:
            print(f"❌ Error in muc_message: {e}")

    async def process_command(self, msg, access_level):
        """معالجة الأوامر"""
        try:
            message_body = msg['body']
            user_nick = msg['mucnick']
            room = msg['from'].bare
            user_jid = msg['from'].bare
            
            if not message_body.startswith('!'):
                return
                
            command_text = message_body[1:].strip()
            parts = command_text.split()
            
            if not parts:
                return
                
            command = parts[0].lower()
            args = ' '.join(parts[1:]) if len(parts) > 1 else ''
            
            command_found = False
            for cmd_info in self.plugin_manager.commands:
                if cmd_info[1] == command:
                    command_found = True
                    cmd_level = AccessLevel(cmd_info[0])
                    min_args = cmd_info[3]
                    
                    if not self.access_control.can_execute_command(cmd_level, access_level):
                        response = f"❌ صلاحية مرفوضة. المستوى المطلوب: {cmd_level.name}"
                        self.send_message(mto=room, mbody=response, mtype='groupchat')
                        return
                    
                    if len(parts) - 1 < min_args:
                        response = f"❌ الاستخدام: !{command} [معطيات] - مطلوب {min_args} معطى/معطيات"
                        self.send_message(mto=room, mbody=response, mtype='groupchat')
                        return
                    
                    try:
                        response = await cmd_info[2](
                            type='groupchat', 
                            jid=room, 
                            nick=user_nick, 
                            text=args
                        )
                        if response:
                            self.send_message(mto=room, mbody=response, mtype='groupchat')
                    except Exception as e:
                        print(f"❌ خطأ في تنفيذ الأمر {command}: {e}")
                        response = f"❌ خطأ في تنفيذ الأمر: {str(e)}"
                        self.send_message(mto=room, mbody=response, mtype='groupchat')
                    return
                    
            if not command_found:
                response = f"❌ أمر غير معروف: {command}. اكتب !help أو !مساعدة للأوامر المتاحة."
                self.send_message(mto=room, mbody=response, mtype='groupchat')
                
        except Exception as e:
            print(f"❌ خطأ عام في معالجة الأمر: {e}")

    async def private_message(self, msg):
        if msg['type'] == 'chat' and msg['body']:
            user_jid = msg['from'].bare
            message_body = msg['body']
            print(f"📩 Private from {user_jid}: {message_body}")
            if message_body.startswith('!'):
                await self.process_private_command(msg)

    async def process_private_command(self, msg):
        try:
            user_jid = msg['from'].bare
            message_body = msg['body']
            command_text = message_body[1:].strip()
            parts = command_text.split()
            if not parts:
                return
            command = parts[0].lower()
            args = ' '.join(parts[1:]) if len(parts) > 1 else ''
            
            # في الرسائل الخاصة، نستخدم user_jid كـ room و nick
            access_level = self.access_control.get_user_access_level(
                user_jid, user_jid, user_jid  # room, user_jid, nick جميعهم نفس القيمة
            )
            
            print(f"🔍 Private command access level for {user_jid}: {access_level.name}")
            
            command_found = False
            for cmd_info in self.plugin_manager.commands:
                if cmd_info[1] == command:
                    command_found = True
                    cmd_level = AccessLevel(cmd_info[0])
                    min_args = cmd_info[3]
                    
                    if not self.access_control.can_execute_command(cmd_level, access_level):
                        response = f"❌ صلاحية مرفوضة. المستوى المطلوب: {cmd_level.name}"
                        self.send_message(mto=user_jid, mbody=response, mtype='chat')
                        return
                    
                    if len(parts) - 1 < min_args:
                        response = f"❌ الاستخدام: !{command} [معطيات] - مطلوب {min_args} معطى/معطيات"
                        self.send_message(mto=user_jid, mbody=response, mtype='chat')
                        return
                    
                    try:
                        response = await cmd_info[2](type='chat', jid=user_jid, nick=user_jid, text=args)
                        if response:
                            self.send_message(mto=user_jid, mbody=response, mtype='chat')
                    except Exception as e:
                        print(f"❌ خطأ في تنفيذ الأمر الخاص {command}: {e}")
                        response = f"❌ خطأ في تنفيذ الأمر: {str(e)}"
                        self.send_message(mto=user_jid, mbody=response, mtype='chat')
                    return
                    
            if not command_found:
                response = f"❌ أمر غير معروف: {command}. اكتب !help أو !مساعدة للأوامر المتاحة."
                self.send_message(mto=user_jid, mbody=response, mtype='chat')
                
        except Exception as e:
            print(f"❌ خطأ في معالجة الأمر الخاص: {e}")

    def send_message(self, mto, mbody, mtype='chat', **kwargs):
        if len(mbody) > self.message_limit:
            mbody = mbody[:self.message_limit-3] + '...'
        super().send_message(mto=mto, mbody=mbody, mtype=mtype, **kwargs)

    def connected(self, event):
        print(f"✅ Connected to XMPP server")

    def disconnected(self, event):
        print("❌ Disconnected from XMPP server")

    def handle_subscribe(self, presence):
        print(f"📨 Subscription request from: {presence['from']}")
        self.send_presence(pto=presence['from'].bare, ptype='subscribed')

    def muc_subject_changed(self, msg):
        print(f"📝 Room subject changed to: {msg['subject']}")

    def muc_invite(self, invite):
        print(f"📨 Received invitation to: {invite['from']}")
        self.plugin['xep_0045'].join_muc(invite['from'], self.nick)

    def handle_presence(self, presence):
        if presence['type'] == 'error':
            print(f"❌ Presence error: {presence['error']}")

# ==================== الأوامر الأساسية (الإنجليزية) ====================
async def cmd_help(type, jid, nick, text):
    bot = get_bot_instance()
    commands = bot.plugin_manager.commands

    if not text:
        help_lines = ["🤖 **Advanced MUC Bot Commands**\n"]
        help_lines.append("**Available Commands:**")
        
        # تجميع الأوامر الفريدة (لتجنب التكرار مع الأوامر المترجمة)
        unique_commands = {}
        for cmd in commands:
            cmd_name = cmd[1]
            if cmd_name not in unique_commands:
                unique_commands[cmd_name] = cmd
        
        for cmd in sorted(unique_commands.values(), key=lambda x: x[1]):
            help_lines.append(f"!{cmd[1]} - {cmd[4]} (level: {cmd[0]})")
        
        help_lines.append("\nType !help <command> for detailed information about a specific command.")
        help_lines.append("اكتب !مساعدة <أمر> لمعلومات مفصلة عن أمر محدد.")
        help_text = "\n".join(help_lines)
    else:
        command_name = text.strip().lower()
        found = False
        for cmd in commands:
            if cmd[1] == command_name:
                help_text = f"**Help for !{cmd[1]}**\n• Level: {cmd[0]}\n• Args: {cmd[3]}\n• Description: {cmd[4]}"
                found = True
                break
        if not found:
            help_text = f"❌ Command !{command_name} not found."
    bot.send_message(mto=jid, mbody=help_text, mtype=type)
    return None

async def cmd_ping(type, jid, nick, text):
    bot = get_bot_instance()
    bot.send_message(mto=jid, mbody="🏓 Pong!", mtype=type)
    return None

async def cmd_time(type, jid, nick, text):
    bot = get_bot_instance()
    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bot.send_message(mto=jid, mbody=f"🕒 Current time: {current_time}", mtype=type)
    return None

async def cmd_uptime(type, jid, nick, text):
    bot = get_bot_instance()
    uptime_seconds = int(time.time() - bot.start_time)
    uptime_str = bot.utils.un_unix(uptime_seconds)
    bot.send_message(mto=jid, mbody=f"⏰ Bot uptime: {uptime_str}", mtype=type)
    return None

async def cmd_status(type, jid, nick, text):
    bot = get_bot_instance()
    status_info = f"""
🤖 **Bot Status**
• Name: {bot.nick}
• Room: {bot.room}
• Commands: {len(bot.plugin_manager.commands)}
• Users in room: {len(bot.megabase)}
• Uptime: {bot.utils.un_unix(int(time.time() - bot.start_time))}
"""
    bot.send_message(mto=jid, mbody=status_info, mtype=type)
    return None

async def cmd_debug_access(type, jid, nick, text):
    """أمر تشخيصي للنظام المبسط"""
    bot = get_bot_instance()
    
    # تحديد ما إذا كانت رسالة خاصة أو جماعية
    is_private = '@conference.' not in jid
    
    if is_private:
        # في الرسائل الخاصة
        user_real_jid = jid
        access_level = bot.access_control.get_user_access_level(jid, user_real_jid, nick)
        is_owner = bot.access_control.is_owner(user_real_jid)
        
        debug_info = f"""
🔍 **Access System Debug for {nick} (PRIVATE MESSAGE)**

**Basic Info:**
• JID: {jid}
• Real JID: {user_real_jid}
• Nick: {nick}
• Message Type: Private

**Access Level:**
• Current: {access_level.name} ({access_level.value})
• Is Owner: {is_owner}

**System Info:**
• Using Simplified Access System
• Private Message Handling: Active
"""
    else:
        # في الغرف
        user_real_jid = jid
        for user in bot.megabase:
            if user[0] == bot.room and user[1] == nick:
                user_real_jid = user[4]
                break
        
        access_level = bot.access_control.get_user_access_level(bot.room, user_real_jid, nick)
        legacy_level, found_jid = bot.access_control.get_level(bot.room, nick)
        is_owner = bot.access_control.is_owner(user_real_jid)
        
        debug_info = f"""
🔍 **Access System Debug for {nick}**

**Basic Info:**
• JID: {jid}
• Real JID: {user_real_jid}
• Nick: {nick}
• Room: {bot.room}

**Access Level:**
• Current: {access_level.name} ({access_level.value})
• Legacy Level: {legacy_level}
• Found JID: {found_jid}
• Is Owner: {is_owner}

**System Info:**
• Using Simplified Access System
• Megabase Entries: {len(bot.megabase)}
• Legacy Levels Mapping: Active
"""
    bot.send_message(mto=jid, mbody=debug_info, mtype=type)
    return None

async def cmd_add_owner(type, jid, nick, text):
    """أمر لإضافة مالك جديد - للمالكين فقط"""
    bot = get_bot_instance()
    
    # تحديد ما إذا كانت رسالة خاصة أو جماعية
    is_private = '@conference.' not in jid
    
    if is_private:
        # في الرسائل الخاصة، نستخدم jid مباشرة
        user_real_jid = jid
    else:
        # في الغرف، نبحث في megabase
        user_real_jid = jid
        for user in bot.megabase:
            if user[0] == bot.room and user[1] == nick:
                user_real_jid = user[4]
                break
    
    # التحقق من أن المستخدم الحالي مالك
    current_access = bot.access_control.get_user_access_level(bot.room, user_real_jid, nick)
    if current_access != AccessLevel.BOT_OWNER:
        response = "❌ هذا الأمر متاح فقط لملاك البوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
        
    if not text:
        response = "❌ يجب تحديد JID المستخدم لإضافته كمالك. الاستخدام: !add_owner <jid>"
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
        
    new_owner_jid = text.strip().lower()
    
    # تنظيف JID من المورد قبل الإضافة
    clean_new_owner_jid = clean_jid(new_owner_jid)
    
    # التحقق من أن JID غير موجود مسبقًا
    existing = bot.db.fetchone('SELECT * FROM bot_owner WHERE jid = ?', (clean_new_owner_jid,))
    if existing:
        response = f"❌ JID {clean_new_owner_jid} موجود بالفعل في قائمة المالكين."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
        
    # إضافة المالك الجديد
    try:
        bot.db.execute('INSERT INTO bot_owner (jid) VALUES (?)', (clean_new_owner_jid,))
        bot.db.commit()
        response = f"✅ تم إضافة {clean_new_owner_jid} كمالك جديد للبوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
    except Exception as e:
        response = f"❌ فشل في إضافة المالك: {e}"
        bot.send_message(mto=jid, mbody=response, mtype=type)
        
    return None

async def cmd_owners(type, jid, nick, text):
    """عرض قائمة مالكي البوت"""
    bot = get_bot_instance()
    owners = bot.db.fetchall('SELECT * FROM bot_owner;')
    if owners:
        owner_list = "\n".join([f"• {owner[0]}" for owner in owners])
        response = f"👑 Bot Owners:\n{owner_list}"
    else:
        response = "❌ No bot owners found in database"
    bot.send_message(mto=jid, mbody=response, mtype=type)
    return None

async def cmd_restart(type, jid, nick, text):
    """إعادة تشغيل البوت حقيقيًا (للمالكين فقط)"""
    bot = get_bot_instance()
    
    # التحقق من الصلاحيات
    current_access = bot.access_control.get_user_access_level(bot.room, jid, nick)
    if current_access != AccessLevel.BOT_OWNER:
        response = "❌ هذا الأمر متاح فقط لملاك البوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
    
    response = "🔄 جاري إعادة تشغيل البوت..."
    bot.send_message(mto=jid, mbody=response, mtype=type)
    
    # إرسال رسالة وداع قبل الإعادة التشغيل
    farewell_msg = "🔄 البوت يعيد التشغيل... سأعود خلال ثوانٍ!"
    if type == 'groupchat':
        bot.send_message(mto=bot.room, mbody=farewell_msg, mtype='groupchat')
    else:
        bot.send_message(mto=jid, mbody=farewell_msg, mtype='chat')
    
    # تأخير قصير لضمان وصول الرسائل
    await asyncio.sleep(2)
    
    try:
        # إعادة تشغيل البوت باستخدام subprocess
        python_executable = sys.executable
        script_path = os.path.abspath(sys.argv[0])
        
        print("🔄 إعادة تشغيل البوت...")
        
        # إغلاق الاتصال بشكل نظيف
        bot.disconnect()
        
        # إعادة تشغيل البرنامج
        os.execv(python_executable, [python_executable, script_path])
        
    except Exception as e:
        print(f"❌ فشل في إعادة التشغيل: {e}")
        # إذا فشل execv، نستخدم طريقة بديلة
        subprocess.Popen([sys.executable, sys.argv[0]])
        sys.exit(0)
    
    return None

async def cmd_halt(type, jid, nick, text):
    """إيقاف البوت كليًا (للمالكين فقط)"""
    bot = get_bot_instance()
    
    # التحقق من الصلاحيات
    current_access = bot.access_control.get_user_access_level(bot.room, jid, nick)
    if current_access != AccessLevel.BOT_OWNER:
        response = "❌ هذا الأمر متاح فقط لملاك البوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
    
    response = "🛑 جاري إيقاف البوت..."
    bot.send_message(mto=jid, mbody=response, mtype=type)
    
    # إرسال رسالة وداع قبل الإيقاف
    farewell_msg = "🛑 البوت يتوقف... إلى اللقاء!"
    if type == 'groupchat':
        bot.send_message(mto=bot.room, mbody=farewell_msg, mtype='groupchat')
    else:
        bot.send_message(mto=jid, mbody=farewell_msg, mtype='chat')
    
    # تأخير قصير لضمان وصول الرسائل
    await asyncio.sleep(2)
    
    print("🛑 إيقاف البوت...")
    
    # إغلاق الاتصال وإيقاف البرنامج
    bot.disconnect()
    sys.exit(0)
    
    return None

# ==================== الأوامر الأساسية (العربية) ====================
async def cmd_help(type, jid, nick, text):
    bot = get_bot_instance()
    commands = bot.plugin_manager.commands

    # الحصول على لغة المستخدم
    user_language = bot.get_user_language(jid, nick)
    
    if not text:
        # تجميع الأوامر الفريدة مع تصفية بناءً على اللغة
        unique_commands = {}
        for cmd in commands:
            cmd_name = cmd[1]
            
            # تصفية الأوامر بناءً على اللغة
            if user_language == 'ar':
                # إذا كانت اللغة عربية، استبعد الأوامر الإنجليزية التي لها نظائر عربية
                if cmd_name in ['help', 'ping', 'time', 'uptime', 'status', 'access', 'add_owner', 'owners', 'restart', 'halt', 'language']:
                    continue
            else:
                # إذا كانت اللغة إنجليزية، استبعد الأوامر العربية التي لها نظائر إنجليزية
                if cmd_name in ['مساعدة', 'بينغ', 'الوقت', 'مدة_التشغيل', 'الحالة', 'صلاحية', 'إضافة_مالك', 'الملاك', 'إعادة_تشغيل', 'إيقاف', 'لغة']:
                    continue
            
            if cmd_name not in unique_commands:
                unique_commands[cmd_name] = cmd
        
        # تقسيم الأوامر إلى فئات حسب المستوى
        basic_commands = []
        admin_commands = []
        owner_commands = []
        
        for cmd in sorted(unique_commands.values(), key=lambda x: x[1]):
            if cmd[0] <= 4:  # أوامر أساسية
                basic_commands.append(cmd)
            elif cmd[0] <= 8:  # أوامر المشرفين
                admin_commands.append(cmd)
            else:  # أوامر الملاك
                owner_commands.append(cmd)
        
        if user_language == 'ar':
            # الرسالة الأولى: الأوامر الأساسية (بالعربية)
            help_lines_1 = ["🤖 **بوت الدردشة المتقدم - قائمة الأوامر**\n"]
            help_lines_1.append("📋 **الأوامر الأساسية (متاحة للجميع):**")
            help_lines_1.append("─" * 40)
            
            for cmd in basic_commands:
                level_name = "أساسي"
                if cmd[0] == 0:
                    level_name = "حد أدنى"
                elif cmd[0] == 1:
                    level_name = "زائر"
                elif cmd[0] == 2:
                    level_name = "زائر+"
                elif cmd[0] == 3:
                    level_name = "مشارك"
                elif cmd[0] == 4:
                    level_name = "مشارك+"
                
                help_lines_1.append(f"!{cmd[1]:<15} - {cmd[4]:<30} [{level_name}]")
            
            help_lines_1.append("\n💡 **طريقة الاستخدام:** !مساعدة <أمر> لمعلومات مفصلة")
            help_lines_1.append("🌐 **اللغات:** !مساعدة (عربي)")
            
            help_text_1 = "\n".join(help_lines_1)
            
            # الرسالة الثانية: أوامر المشرفين والملاك (بالعربية)
            help_lines_2 = ["🤖 **بوت الدردشة المتقدم - أوامر الإدارة**\n"]
            
            if admin_commands:
                help_lines_2.append("🛡️ **أوامر المشرفين:**")
                help_lines_2.append("─" * 40)
                for cmd in admin_commands:
                    level_name = "مشرف"
                    if cmd[0] == 5:
                        level_name = "مشرف عادي"
                    elif cmd[0] == 6:
                        level_name = "مشرف عضو"
                    elif cmd[0] == 7:
                        level_name = "مشرف مدير"
                    elif cmd[0] == 8:
                        level_name = "مشرف مالك"
                    
                    help_lines_2.append(f"!{cmd[1]:<15} - {cmd[4]:<30} [{level_name}]")
            
            if owner_commands:
                help_lines_2.append("\n👑 **أوامر ملاك البوت:**")
                help_lines_2.append("─" * 40)
                for cmd in owner_commands:
                    help_lines_2.append(f"!{cmd[1]:<15} - {cmd[4]:<30} [للملاك فقط]")
            
            help_lines_2.append("\n📊 **الإحصائيات:**")
            help_lines_2.append(f"• إجمالي الأوامر: {len(unique_commands)}")
            help_lines_2.append(f"• أساسية: {len(basic_commands)} | مشرفين: {len(admin_commands)} | ملاك: {len(owner_commands)}")
            help_lines_2.append(f"• مدة التشغيل: {bot.utils.un_unix(int(time.time() - bot.start_time))}")
            
            help_text_2 = "\n".join(help_lines_2)
            
        else:
            # الرسالة الأولى: الأوامر الأساسية (بالإنجليزية)
            help_lines_1 = ["🤖 **Advanced MUC Bot - Commands Help**\n"]
            help_lines_1.append("📋 **Basic Commands (Available to all):**")
            help_lines_1.append("─" * 40)
            
            for cmd in basic_commands:
                level_name = "Basic"
                if cmd[0] == 0:
                    level_name = "Minimal"
                elif cmd[0] == 1:
                    level_name = "Visitor"
                elif cmd[0] == 2:
                    level_name = "Visitor+"
                elif cmd[0] == 3:
                    level_name = "Participant"
                elif cmd[0] == 4:
                    level_name = "Participant+"
                
                help_lines_1.append(f"!{cmd[1]:<15} - {cmd[4]:<30} [{level_name}]")
            
            help_lines_1.append("\n💡 **Usage:** !help <command> for detailed info")
            help_lines_1.append("🌐 **Languages:** !help (English)")
            
            help_text_1 = "\n".join(help_lines_1)
            
            # الرسالة الثانية: أوامر المشرفين والملاك (بالإنجليزية)
            help_lines_2 = ["🤖 **Advanced MUC Bot - Admin Commands**\n"]
            
            if admin_commands:
                help_lines_2.append("🛡️ **Moderator Commands:**")
                help_lines_2.append("─" * 40)
                for cmd in admin_commands:
                    level_name = "Moderator"
                    if cmd[0] == 5:
                        level_name = "Mod None"
                    elif cmd[0] == 6:
                        level_name = "Mod Member"
                    elif cmd[0] == 7:
                        level_name = "Mod Admin"
                    elif cmd[0] == 8:
                        level_name = "Mod Owner"
                    
                    help_lines_2.append(f"!{cmd[1]:<15} - {cmd[4]:<30} [{level_name}]")
            
            if owner_commands:
                help_lines_2.append("\n👑 **Bot Owner Commands:**")
                help_lines_2.append("─" * 40)
                for cmd in owner_commands:
                    help_lines_2.append(f"!{cmd[1]:<15} - {cmd[4]:<30} [Owner Only]")
            
            help_lines_2.append("\n📊 **Statistics:**")
            help_lines_2.append(f"• Total Commands: {len(unique_commands)}")
            help_lines_2.append(f"• Basic: {len(basic_commands)} | Moderator: {len(admin_commands)} | Owner: {len(owner_commands)}")
            help_lines_2.append(f"• Bot Uptime: {bot.utils.un_unix(int(time.time() - bot.start_time))}")
            
            help_text_2 = "\n".join(help_lines_2)
        
        # إرسال الرسائل مع التحقق من الطول
        if len(help_text_1) > 10000:
            help_text_1 = help_text_1[:9997] + "..."
        if len(help_text_2) > 10000:
            help_text_2 = help_text_2[:9997] + "..."
        
        # إرسال الرسائل مع تأخير بسيط بينهما
        bot.send_message(mto=jid, mbody=help_text_1, mtype=type)
        await asyncio.sleep(0.5)  # تأخير نصف ثانية بين الرسائل
        bot.send_message(mto=jid, mbody=help_text_2, mtype=type)
        
    else:
        # البحث عن أمر محدد
        command_name = text.strip().lower()
        found = False
        for cmd in commands:
            if cmd[1] == command_name:
                if user_language == 'ar':
                    # بناء معلومات مفصلة عن الأمر (بالعربية)
                    level_names = {
                        0: "صلاحية دنيا", 1: "زائر (بدون)", 2: "زائر (عضو)",
                        3: "مشارك (بدون)", 4: "مشارك (عضو)", 5: "مشرف (بدون)",
                        6: "مشرف (عضو)", 7: "مشرف (مدير)", 8: "مشرف (مالك)",
                        9: "للملاك فقط"
                    }
                    
                    level_name = level_names.get(cmd[0], f"المستوى {cmd[0]}")
                    
                    help_details = [
                        f"🔍 **مساعدة مفصلة للأمر: !{cmd[1]}**",
                        "─" * 50,
                        f"📝 **الوصف:** {cmd[4]}",
                        f"🛡️ **مستوى الصلاحية:** {level_name}",
                        f"🔢 **الحد الأدنى للمعطيات:** {cmd[3]}",
                        f"💬 **الأمر:** !{cmd[1]}",
                    ]
                    
                    # إضافة أمثلة استخدام بناءً على نوع الأمر
                    if cmd[3] > 0:
                        help_details.append(f"📋 **مثال الاستخدام:** !{cmd[1]} <معطيات>")
                    else:
                        help_details.append(f"📋 **مثال الاستخدام:** !{cmd[1]}")
                    
                    help_details.append("\n💡 **ملاحظة:** استخدم !مساعدة لعرض جميع الأوامر")
                    
                else:
                    # بناء معلومات مفصلة عن الأمر (بالإنجليزية)
                    level_names = {
                        0: "Minimal Access", 1: "Visitor (None)", 2: "Visitor (Member)",
                        3: "Participant (None)", 4: "Participant (Member)", 5: "Moderator (None)",
                        6: "Moderator (Member)", 7: "Moderator (Admin)", 8: "Moderator (Owner)",
                        9: "Bot Owner Only"
                    }
                    
                    level_name = level_names.get(cmd[0], f"Level {cmd[0]}")
                    
                    help_details = [
                        f"🔍 **Detailed Help for: !{cmd[1]}**",
                        "─" * 50,
                        f"📝 **Description:** {cmd[4]}",
                        f"🛡️ **Access Level:** {level_name}",
                        f"🔢 **Minimum Arguments:** {cmd[3]}",
                        f"💬 **Command:** !{cmd[1]}",
                    ]
                    
                    # إضافة أمثلة استخدام بناءً على نوع الأمر
                    if cmd[3] > 0:
                        help_details.append(f"📋 **Usage Example:** !{cmd[1]} <arguments>")
                    else:
                        help_details.append(f"📋 **Usage Example:** !{cmd[1]}")
                    
                    help_details.append("\n💡 **Note:** Use !help for all commands list")
                
                help_text = "\n".join(help_details)
                found = True
                break
        
        if not found:
            if user_language == 'ar':
                help_text = f"❌ الأمر !{command_name} غير موجود.\n💡 استخدم !مساعدة لرؤية جميع الأوامر المتاحة."
            else:
                help_text = f"❌ Command !{command_name} not found.\n💡 Use !help to see all available commands."
        
        # التحقق من طول الرسالة التفصيلية
        if len(help_text) > 10000:
            help_text = help_text[:9997] + "..."
        
        bot.send_message(mto=jid, mbody=help_text, mtype=type)
    
    return None

async def cmd_help_ar(type, jid, nick, text):
    """نسخة عربية من الأمر - توجيه مباشر إلى cmd_help مع اللغة العربية"""
    bot = get_bot_instance()
    
    # تعيين اللغة العربية للمستخدم مؤقتاً لهذا الاستدعاء
    bot.set_user_language(jid, 'ar')
    
    # استدعاء الدالة الرئيسية
    return await cmd_help(type, jid, nick, text)
async def cmd_ping_ar(type, jid, nick, text):
    bot = get_bot_instance()
    bot.send_message(mto=jid, mbody="🏓 بونغ!", mtype=type)
    return None

async def cmd_time_ar(type, jid, nick, text):
    bot = get_bot_instance()
    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bot.send_message(mto=jid, mbody=f"🕒 الوقت الحالي: {current_time}", mtype=type)
    return None

async def cmd_uptime_ar(type, jid, nick, text):
    bot = get_bot_instance()
    uptime_seconds = int(time.time() - bot.start_time)
    uptime_str = bot.utils.un_unix(uptime_seconds)
    bot.send_message(mto=jid, mbody=f"⏰ مدة تشغيل البوت: {uptime_str}", mtype=type)
    return None

async def cmd_status_ar(type, jid, nick, text):
    bot = get_bot_instance()
    status_info = f"""
🤖 **حالة البوت**
• الاسم: {bot.nick}
• الغرفة: {bot.room}
• عدد الأوامر: {len(bot.plugin_manager.commands)}
• المستخدمين في الغرفة: {len(bot.megabase)}
• مدة التشغيل: {bot.utils.un_unix(int(time.time() - bot.start_time))}
"""
    bot.send_message(mto=jid, mbody=status_info, mtype=type)
    return None

async def cmd_debug_access_ar(type, jid, nick, text):
    """أمر تشخيصي للنظام المبسط (بالعربية)"""
    bot = get_bot_instance()
    
    # تحديد ما إذا كانت رسالة خاصة أو جماعية
    is_private = '@conference.' not in jid
    
    if is_private:
        # في الرسائل الخاصة
        user_real_jid = jid
        access_level = bot.access_control.get_user_access_level(jid, user_real_jid, nick)
        is_owner = bot.access_control.is_owner(user_real_jid)
        
        debug_info = f"""
🔍 **تشخيص نظام الصلاحيات لـ {nick} (رسالة خاصة)**

**المعلومات الأساسية:**
• JID: {jid}
• JID الحقيقي: {user_real_jid}
• الاسم: {nick}
• نوع الرسالة: خاصة

**مستوى الصلاحية:**
• الحالي: {access_level.name} ({access_level.value})
• مالك: {is_owner}

**معلومات النظام:**
• استخدام نظام الصلاحيات المبسط
• معالجة الرسائل الخاصة: نشط
"""
    else:
        # في الغرف
        user_real_jid = jid
        for user in bot.megabase:
            if user[0] == bot.room and user[1] == nick:
                user_real_jid = user[4]
                break
        
        access_level = bot.access_control.get_user_access_level(bot.room, user_real_jid, nick)
        legacy_level, found_jid = bot.access_control.get_level(bot.room, nick)
        is_owner = bot.access_control.is_owner(user_real_jid)
        
        debug_info = f"""
🔍 **تشخيص نظام الصلاحيات لـ {nick}**

**المعلومات الأساسية:**
• JID: {jid}
• JID الحقيقي: {user_real_jid}
• الاسم: {nick}
• الغرفة: {bot.room}

**مستوى الصلاحية:**
• الحالي: {access_level.name} ({access_level.value})
• المستوى القديم: {legacy_level}
• JID الذي تم العثور عليه: {found_jid}
• مالك: {is_owner}

**معلومات النظام:**
• استخدام نظام الصلاحيات المبسط
• عدد المدخلات في قاعدة البيانات: {len(bot.megabase)}
• تعيين المستويات القديم: نشط
"""
    bot.send_message(mto=jid, mbody=debug_info, mtype=type)
    return None

async def cmd_add_owner_ar(type, jid, nick, text):
    """أمر لإضافة مالك جديد - للمالكين فقط (بالعربية)"""
    bot = get_bot_instance()
    
    # تحديد ما إذا كانت رسالة خاصة أو جماعية
    is_private = '@conference.' not in jid
    
    if is_private:
        # في الرسائل الخاصة، نستخدم jid مباشرة
        user_real_jid = jid
    else:
        # في الغرف، نبحث في megabase
        user_real_jid = jid
        for user in bot.megabase:
            if user[0] == bot.room and user[1] == nick:
                user_real_jid = user[4]
                break
    
    # التحقق من أن المستخدم الحالي مالك
    current_access = bot.access_control.get_user_access_level(bot.room, user_real_jid, nick)
    if current_access != AccessLevel.BOT_OWNER:
        response = "❌ هذا الأمر متاح فقط لملاك البوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
        
    if not text:
        response = "❌ يجب تحديد JID المستخدم لإضافته كمالك. الاستخدام: !إضافة_مالك <jid>"
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
        
    new_owner_jid = text.strip().lower()
    
    # تنظيف JID من المورد قبل الإضافة
    clean_new_owner_jid = clean_jid(new_owner_jid)
    
    # التحقق من أن JID غير موجود مسبقًا
    existing = bot.db.fetchone('SELECT * FROM bot_owner WHERE jid = ?', (clean_new_owner_jid,))
    if existing:
        response = f"❌ JID {clean_new_owner_jid} موجود بالفعل في قائمة المالكين."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
        
    # إضافة المالك الجديد
    try:
        bot.db.execute('INSERT INTO bot_owner (jid) VALUES (?)', (clean_new_owner_jid,))
        bot.db.commit()
        response = f"✅ تم إضافة {clean_new_owner_jid} كمالك جديد للبوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
    except Exception as e:
        response = f"❌ فشل في إضافة المالك: {e}"
        bot.send_message(mto=jid, mbody=response, mtype=type)
        
    return None

async def cmd_owners_ar(type, jid, nick, text):
    """عرض قائمة مالكي البوت (بالعربية)"""
    bot = get_bot_instance()
    owners = bot.db.fetchall('SELECT * FROM bot_owner;')
    if owners:
        owner_list = "\n".join([f"• {owner[0]}" for owner in owners])
        response = f"👑 ملاك البوت:\n{owner_list}"
    else:
        response = "❌ لم يتم العثور على ملاك للبوت في قاعدة البيانات"
    bot.send_message(mto=jid, mbody=response, mtype=type)
    return None

async def cmd_restart_ar(type, jid, nick, text):
    """إعادة تشغيل البوت حقيقيًا (للمالكين فقط) (بالعربية)"""
    bot = get_bot_instance()
    
    # التحقق من الصلاحيات
    current_access = bot.access_control.get_user_access_level(bot.room, jid, nick)
    if current_access != AccessLevel.BOT_OWNER:
        response = "❌ هذا الأمر متاح فقط لملاك البوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
    
    response = "🔄 جاري إعادة تشغيل البوت..."
    bot.send_message(mto=jid, mbody=response, mtype=type)
    
    # إرسال رسالة وداع قبل الإعادة التشغيل
    farewell_msg = "🔄 البوت يعيد التشغيل... سأعود خلال ثوانٍ!"
    if type == 'groupchat':
        bot.send_message(mto=bot.room, mbody=farewell_msg, mtype='groupchat')
    else:
        bot.send_message(mto=jid, mbody=farewell_msg, mtype='chat')
    
    # تأخير قصير لضمان وصول الرسائل
    await asyncio.sleep(2)
    
    try:
        # إعادة تشغيل البوت باستخدام subprocess
        python_executable = sys.executable
        script_path = os.path.abspath(sys.argv[0])
        
        print("🔄 إعادة تشغيل البوت...")
        
        # إغلاق الاتصال بشكل نظيف
        bot.disconnect()
        
        # إعادة تشغيل البرنامج
        os.execv(python_executable, [python_executable, script_path])
        
    except Exception as e:
        print(f"❌ فشل في إعادة التشغيل: {e}")
        # إذا فشل execv، نستخدم طريقة بديلة
        subprocess.Popen([sys.executable, sys.argv[0]])
        sys.exit(0)
    
    return None

async def cmd_halt_ar(type, jid, nick, text):
    """إيقاف البوت كليًا (للمالكين فقط) (بالعربية)"""
    bot = get_bot_instance()
    
    # التحقق من الصلاحيات
    current_access = bot.access_control.get_user_access_level(bot.room, jid, nick)
    if current_access != AccessLevel.BOT_OWNER:
        response = "❌ هذا الأمر متاح فقط لملاك البوت."
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
    
    response = "🛑 جاري إيقاف البوت..."
    bot.send_message(mto=jid, mbody=response, mtype=type)
    
    # إرسال رسالة وداع قبل الإيقاف
    farewell_msg = "🛑 البوت يتوقف... إلى اللقاء!"
    if type == 'groupchat':
        bot.send_message(mto=bot.room, mbody=farewell_msg, mtype='groupchat')
    else:
        bot.send_message(mto=jid, mbody=farewell_msg, mtype='chat')
    
    # تأخير قصير لضمان وصول الرسائل
    await asyncio.sleep(2)
    
    print("🛑 إيقاف البوت...")
    
    # إغلاق الاتصال وإيقاف البرنامج
    bot.disconnect()
    sys.exit(0)
    
    return None

# ==================== أوامر اللغة الجديدة ====================
async def cmd_language(type, jid, nick, text):
    """تغيير لغة البوت للمستخدم"""
    bot = get_bot_instance()
    
    if not text:
        current_lang = bot.get_user_language(jid, nick)
        lang_name = "Arabic" if current_lang == 'ar' else "English"
        response = f"🌐 Your current language: {lang_name} ({current_lang})\nAvailable languages: ar, en\nUsage: !language <ar|en>"
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
    
    lang = text.strip().lower()
    if lang in ['ar', 'en']:
        if bot.set_user_language(jid, lang):
            lang_name = "Arabic" if lang == 'ar' else "English"
            response = f"✅ Language set to: {lang_name} ({lang})"
        else:
            response = "❌ Failed to set language"
    else:
        response = "❌ Invalid language. Use 'ar' for Arabic or 'en' for English."
    
    bot.send_message(mto=jid, mbody=response, mtype=type)
    return None

async def cmd_language_ar(type, jid, nick, text):
    """تغيير لغة البوت للمستخدم (بالعربية)"""
    bot = get_bot_instance()
    
    if not text:
        current_lang = bot.get_user_language(jid, nick)
        lang_name = "العربية" if current_lang == 'ar' else "الإنجليزية"
        response = f"🌐 لغتك الحالية: {lang_name} ({current_lang})\nاللغات المتاحة: ar, en\nالاستخدام: !لغة <ar|en>"
        bot.send_message(mto=jid, mbody=response, mtype=type)
        return None
    
    lang = text.strip().lower()
    if lang in ['ar', 'en']:
        if bot.set_user_language(jid, lang):
            lang_name = "العربية" if lang == 'ar' else "الإنجليزية"
            response = f"✅ تم تعيين اللغة إلى: {lang_name} ({lang})"
        else:
            response = "❌ فشل في تعيين اللغة"
    else:
        response = "❌ لغة غير صالحة. استخدم 'ar' للعربية أو 'en' للإنجليزية."
    
    bot.send_message(mto=jid, mbody=response, mtype=type)
    return None

_bot_instance = None

def get_bot_instance():
    """الحصول على نسخة البوت بأمان"""
    global _bot_instance
    if _bot_instance is None:
        raise RuntimeError("Bot instance not initialized yet")
    return _bot_instance

# الأوامر الأساسية (الإنجليزية)
CORE_COMMANDS_EN = [
    (0, 'help', cmd_help, 0, 'Show help information'),
    (0, 'ping', cmd_ping, 0, 'Test bot responsiveness'),
    (0, 'time', cmd_time, 0, 'Show current time'),
    (0, 'uptime', cmd_uptime, 0, 'Show bot uptime'),
    (0, 'status', cmd_status, 0, 'Show bot status'),
    (0, 'access', cmd_debug_access, 0, 'Debug access system'),
    (9, 'add_owner', cmd_add_owner, 1, 'Add a new bot owner (Bot Owners only)'),
    (0, 'owners', cmd_owners, 0, 'Show bot owners'),
    (9, 'restart', cmd_restart, 0, 'Restart the bot completely (Bot Owners only)'),
    (9, 'halt', cmd_halt, 0, 'Shutdown the bot completely (Bot Owners only)'),
    (0, 'language', cmd_language, 0, 'Change bot language for your user'),
]

# الأوامر الأساسية (العربية)
CORE_COMMANDS_AR = [
    (0, 'مساعدة', cmd_help_ar, 0, 'عرض معلومات المساعدة'),
    (0, 'بينغ', cmd_ping_ar, 0, 'اختبار استجابة البوت'),
    (0, 'الوقت', cmd_time_ar, 0, 'عرض الوقت الحالي'),
    (0, 'مدة_التشغيل', cmd_uptime_ar, 0, 'عرض مدة تشغيل البوت'),
    (0, 'الحالة', cmd_status_ar, 0, 'عرض حالة البوت'),
    (0, 'صلاحية', cmd_debug_access_ar, 0, 'تشخيص نظام الصلاحيات'),
    (9, 'إضافة_مالك', cmd_add_owner_ar, 1, 'إضافة مالك جديد للبوت (للملاك فقط)'),
    (0, 'الملاك', cmd_owners_ar, 0, 'عرض ملاك البوت'),
    (9, 'إعادة_تشغيل', cmd_restart_ar, 0, 'إعادة تشغيل البوت كلياً (للملاك فقط)'),
    (9, 'إيقاف', cmd_halt_ar, 0, 'إيقاف البوت كلياً (للملاك فقط)'),
    (0, 'لغة', cmd_language_ar, 0, 'تغيير لغة البوت للمستخدم'),
]

async def main():
    print("🚀 Starting Advanced MUC Bot with Bilingual Support...")
    print("📁 Using configuration from config.py")
    
    try:
        config_manager = ConfigManager()
        bot = FullFeaturedMUCBot(config_manager)
        if await bot.connect_and_start():
            await asyncio.Future()
        else:
            print("❌ Failed to connect to XMPP server")
    except KeyboardInterrupt:
        print("\n👋 Bot stopped by user")
    except Exception as e:
        print(f"❌ Fatal error: {e}")

if __name__ == "__main__":
    asyncio.run(main())