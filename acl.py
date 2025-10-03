#!/usr/bin/python3
# -*- coding: utf-8 -*-

import re
import time
import json
import asyncio  # ✅ تم الاستيراد
import hashlib
import sys
import slixmpp
from datetime import datetime, timedelta

class ACLPlugin:
    """
    Advanced Access Control List Plugin for MUC management
    متوافق مع نظام الصلاحيات واللغات الجديد في main.py
    """
    
    def __init__(self):
        self.acl_acts = [
            'msg', 'prs', 'prs_change', 'prs_join', 'role', 'role_change', 'role_join', 
            'aff', 'aff_change', 'aff_join', 'nick', 'nick_change', 'nick_join', 
            'all', 'all_change', 'all_join', 'jid', 'jidfull', 'res', 'age', 'ver', 'vcard'
        ]
        self.acl_actions = ['show', 'del', 'clear'] + self.acl_acts
        self.acl_actions.sort()
        
        self.acl_ver_tmp = {}
        self.acl_vcard_tmp = {}
        
        # Access level names متوافقة مع النظام الجديد
        self.unlevl = {
            -1: 'ignored',
            0: 'minimal',
            1: 'visitor_none',
            2: 'visitor_member', 
            3: 'participant_none',
            4: 'participant_member',
            5: 'moderator_none',
            6: 'moderator_member',
            7: 'moderator_admin',
            8: 'moderator_owner',
            9: 'bot_owner'
        }

        # نصوص مترجمة
        self.translations = {
            'en': {
                'plugin_loaded': '✅ ACL Plugin loaded - Compatible with new access system',
                'error_getting_level': '❌ Error getting user level: {error}',
                'permission_denied': '❌ You need at least member permissions to {action}',
                'no_rules': '🔐 No ACL rules for {jid}',
                'rules_header': '🔐 ACL rules for {jid}:',
                'rule_format': '{level} | {action} {type} {text} -> {command}{timeout}',
                'unknown_level': 'unknown',
                'add_success': '✅ Added',
                'delete_success': '✅ Deleted',
                'executed': '✅ Executed',
                'invalid_time': '❌ Invalid time format: {time}',
                'missing_args': '❌ Error: missing arguments',
                'invalid_action': '❌ Invalid action. Available: {actions}',
                'invalid_pattern': '❌ Invalid regular expression',
                'clear_success': '✅ Cleared {count} ACL rules for {room}',
                'clear_error': '❌ Error clearing ACL rules: {error}',
                'acl_action': '🛡️ ACL action: {command}',
                'help_title': '🔐 **ACL Commands for {nick}:**',
                'help_basic': '**Basic Commands:**',
                'help_management': '**Rule Management:**',
                'help_actions': '**Actions:** {actions}',
                'help_types': '**Types:** sub, !sub, exp, !exp, cexp, !cexp, =, !=, <, >, <=, >=',
                'help_examples': '**Examples:**',
                'help_example1': '`!acl msg = hello !echo Welcome!` - Respond to "hello"',
                'help_example2': '`!acl prs_join exp bad_user.* !kick` - Kick users with names containing "bad_user"',
                'help_example3': '`!acl /30m msg sub annoying_message !mute` - Temporary rule (30 minutes)',
                'help_levels': '**Permission Levels:**',
                'help_levels_desc': '• 0-1: Visitor - View rules only\n• 2-4: Member - Add and delete rules\n• 5-8: Moderator - Clear rules\n• 9: Owner - All permissions'
            },
            'ar': {
                'plugin_loaded': '✅ تم تحميل ملحق ACL - متوافق مع نظام الصلاحيات الجديد',
                'error_getting_level': '❌ خطأ في جلب مستوى المستخدم: {error}',
                'permission_denied': '❌ تحتاج إلى صلاحية عضو على الأقل لـ {action}',
                'no_rules': '🔐 لا توجد قواعد ACL لـ {jid}',
                'rules_header': '🔐 قواعد ACL لـ {jid}:',
                'rule_format': '{level} | {action} {type} {text} -> {command}{timeout}',
                'unknown_level': 'مجهول',
                'add_success': '✅ تم الإضافة',
                'delete_success': '✅ تم الحذف',
                'executed': '✅ تم التنفيذ',
                'invalid_time': '❌ تنسوق وقت غير صالح: {time}',
                'missing_args': '❌ خطأ: معطيات ناقصة',
                'invalid_action': '❌ إجراء غير صالح. المتاح: {actions}',
                'invalid_pattern': '❌ تعبير منتظم غير صالح',
                'clear_success': '✅ تم مسح {count} قاعدة ACL لـ {room}',
                'clear_error': '❌ خطأ في مسح قواعد ACL: {error}',
                'acl_action': '🛡️ إجراء ACL: {command}',
                'help_title': '🔐 **أوامر ACL لـ {nick}:**',
                'help_basic': '**الأوامر الأساسية:**',
                'help_management': '**إدارة القواعد:**',
                'help_actions': '**الإجراءات:** {actions}',
                'help_types': '**الأنواع:** sub, !sub, exp, !exp, cexp, !cexp, =, !=, <, >, <=, >=',
                'help_examples': '**الأمثلة:**',
                'help_example1': '`!acl msg = مرحبا !echo أهلاً وسهلاً!` - الرد على "مرحبا"',
                'help_example2': '`!acl prs_join exp مستخدم_سيء.* !kick` - طرد المستخدمين الذين تحتوي أسماؤهم على "مستخدم_سيء"',
                'help_example3': '`!acl /30m msg sub رسالة_مزعجة !mute` - قاعدة مؤقتة (30 دقيقة)',
                'help_levels': '**مستويات الصلاحية:**',
                'help_levels_desc': '• 0-1: زائر - عرض القواعد فقط\n• 2-4: عضو - إضافة وحذف القواعد\n• 5-8: مشرف - مسح القواعد\n• 9: مالك - جميع الصلاحيات'
            }
        }

    def get_text(self, key, jid=None, **kwargs):
        """الحصول على النص المترجم بناءً على لغة المستخدم"""
        try:
            if not hasattr(self, 'bot') or not self.bot:
                # استخدام الإنجليزية كافتراضي إذا لم يتم تهيئة البوت بعد
                language = 'en'
            else:
                # استخدام نظام اللغات من البوت الرئيسي
                language = self.bot.get_user_language(jid) if jid else self.bot.default_language
            
            # الحصول على النص المترجم
            if language in self.translations and key in self.translations[language]:
                text = self.translations[language][key]
                return text.format(**kwargs) if kwargs else text
            else:
                # الرجوع إلى الإنجليزية إذا لم يكن النص موجوداً في اللغة المطلوبة
                if key in self.translations['en']:
                    text = self.translations['en'][key]
                    return text.format(**kwargs) if kwargs else text
                else:
                    return key
        except Exception as e:
            print(f"❌ Error in get_text: {e}")
            return key

    def setup(self, bot):
        """إعداد البلجن - دالة مطلوبة من النظام الرئيسي"""
        self.bot = bot
        
        # ✅ تسجيل معالجات الأحداث (ليست أوامر)
        bot.add_event_handler("groupchat_message", self.filter_messages)
        bot.add_event_handler("muc::%s::got_online" % bot.room, self.filter_presence)
        bot.add_event_handler("muc::%s::got_offline" % bot.room, self.handle_presence_unavailable)
        
        print(self.get_text('plugin_loaded'))
        
        # ✅ تعريف الأوامر لتسجيلها في النظام المركزي
        commands = [
            (2, 'acl', self.cmd_acl, 0, 'ACL access control management'),
            (2, 'aclshow', self.cmd_acl_show, 0, 'Show ACL rules'),
            (3, 'aclclear', self.cmd_acl_clear, 0, 'Clear all ACL rules (Owners only)'),
            (2, 'acldel', self.cmd_acl_del, 0, 'Delete ACL rule'),
        ]
        
        # إضافة أوامر لكل ACL action
        for action in self.acl_acts:
            commands.append((2, f'acl{action}', self.cmd_acl_add, 0, f'Add ACL rule for {action}'))
        
        return {
            "name": "ACL Manager",
            "version": "4.1",
            "description": "Advanced Access Control List management system with multilingual support",
            "commands": commands  # ✅ إرجاع الأوامر للنظام المركزي
        }

    # ████████ دوال الأوامر الجديدة غير المتزامنة ████████
    
    async def get_user_level_async(self, room, user_jid, user_nick):
        """
        🔍 جلب مستوى صلاحية العضو عبر النظام الجديد
        الوظيفة: تستخدم نظام الصلاحيات المحدث في main.py للحصول على مستوى المستخدم
        """
        try:
            access_level = await self.bot.access_control.get_user_access_level_async(room, user_jid, user_nick)
            return access_level.value  # إرجاع القيمة الرقمية للمستوى
        except Exception as e:
            print(self.get_text('error_getting_level', error=str(e)))
            return 0  # مستوى افتراضي عند الخطأ

    async def check_permission_async(self, room, user_jid, user_nick, required_level, action_name=""):
        """
        🔒 التحقق من صلاحية المستخدم لأداء عمل
        الوظيفة: مقارنة مستوى المستخدم الفعلي بالمستوى المطلوب للتنفيذ
        """
        user_level = await self.get_user_level_async(room, user_jid, user_nick)
        
        if user_level < required_level:
            if action_name:
                return False, self.get_text('permission_denied', jid=user_jid, action=action_name)
            return False, self.get_text('permission_denied', jid=user_jid, action="perform this action")
        
        return True, ""

    async def cmd_acl(self, type, jid, nick, text):
        """
        🎯 الأمر الرئيسي لإدارة ACL
        الوظيفة: معالجة جميع أوامر ACL (عرض، مسح، إضافة، حذف)
        """
        args = text.split() if text else []
        return await self.handle_acl_command_async(type, jid, nick, args)

    async def cmd_acl_show(self, type, jid, nick, text):
        """
        📋 عرض قواعد ACL
        الوظيفة: عرض القواعد الحالية مع إمكانية التصفية بنمط معين
        """
        args = text.split() if text else []
        pattern = args[0] if len(args) > 0 else '%'
        
        # التحقق من الصلاحية
        has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 2, "view ACL rules")
        if not has_permission:
            return error_msg
            
        return self.acl_show(jid, nick, pattern)

    async def cmd_acl_clear(self, type, jid, nick, text):
        """
        🗑️ مسح جميع قواعد ACL
        الوظيفة: حذف جميع القواعد (للمشرفين والملاك فقط)
        """
        # التحقق من الصلاحية - مستوى 3 (مشرف) أو أعلى
        has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 3, "clear ACL rules")
        if not has_permission:
            return error_msg
            
        return self.acl_clear(jid, nick)

    async def cmd_acl_del(self, type, jid, nick, text):
        """
        ❌ حذف قاعدة ACL محددة
        الوظيفة: حذف قاعدة معينة بناءً على المعطيات
        """
        args = text.split() if text else []
        
        # التحقق من الصلاحية
        has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 2, "delete ACL rules")
        if not has_permission:
            return error_msg
            
        return self.acl_add_del(jid, nick, args, False)

    async def cmd_acl_add(self, type, jid, nick, text):
        """
        ➕ إضافة قاعدة ACL جديدة
        الوظيفة: إنشاء قاعدة جديدة للتحكم في السلوك التلقائي
        """
        # استخراج اسم الأمر من نوع الاستدعاء
        command_name = type
        args = text.split() if text else []
        
        # التحقق من الصلاحية
        has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 2, "add ACL rules")
        if not has_permission:
            return error_msg
        
        # إضافة اسم الأمر كأول عنصر في args
        full_args = [command_name.replace('acl', '')] + args
        return self.acl_add_del(jid, nick, full_args, True)

    async def handle_acl_command_async(self, type, jid, nick, args):
        """
        🎛️ معالج الأوامر غير المتزامن لـ ACL
        الوظيفة: توجيه الأوامر إلى الدوال المناسبة بناءً على النوع
        """
        if not args:
            return self.show_acl_help(jid, nick)
        
        command = args[0].lower()
        
        if command == 'show':
            pattern = args[1] if len(args) > 1 else '%'
            
            # التحقق من الصلاحية
            has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 2, "view ACL rules")
            if not has_permission:
                return error_msg
                
            return self.acl_show(jid, nick, pattern)
            
        elif command == 'clear':
            # التحقق من الصلاحية - مستوى 3 (مشرف) أو أعلى
            has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 3, "clear ACL rules")
            if not has_permission:
                return error_msg
                
            return self.acl_clear(jid, nick)
            
        elif command == 'del':
            # التحقق من الصلاحية
            has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 2, "delete ACL rules")
            if not has_permission:
                return error_msg
                
            return self.acl_add_del(jid, nick, args[1:], False)
            
        elif command in self.acl_acts:
            # التحقق من الصلاحية
            has_permission, error_msg = await self.check_permission_async(jid, jid, nick, 2, "add ACL rules")
            if not has_permission:
                return error_msg
                
            return self.acl_add_del(jid, nick, args, True)
        else:
            return self.show_acl_help(jid, nick)

    # ████████ الدوال الأساسية المعدلة ████████

    def acl_show(self, jid, nick, text):
        """
        📊 عرض قواعد ACL
        الوظيفة: استرجاع وعرض القواعد من قاعدة البيانات مع إمكانية التصفية
        """
        # محاكاة استعلام قاعدة البيانات - استبدل بقاعدة بيانات حقيقية
        acl_rules = self.get_acl_rules(jid, text)
        
        if acl_rules:
            msg = f"🔐 قواعد ACL لـ {jid}:\n"
            for rule in acl_rules:
                level_name = self.unlevl.get(rule['level'], 'مجهول')
                timeout_info = f" [ينتهي: {self.format_time(rule['timeout'])}]" if rule['timeout'] else ""
                msg += f"\n{level_name} | {rule['action']} {rule['type']} {rule['text']} -> {rule['command']}{timeout_info}"
            return msg
        else:
            return f"🔐 لا توجد قواعد ACL لـ {jid}"

    def acl_add_del(self, jid, nick, text, is_add):
        """
        ➕❌ إضافة أو حذف قاعدة ACL
        الوظيفة: معالجة إنشاء أو إزالة القواعد مع التحقق من الصياغة
        """
        silent = False
        timeout = 0
        level = 9  # المستوى الافتراضي: أي مستوى
        
        # تحليل الإعلامات
        while text and text[0].startswith('/'):
            if text[0] == '/silent':
                silent = True
            else:
                # تحليل الوقت مثل /30s, /5m, /1h, /1d
                time_str = text[0][1:]
                timeout_duration = self.parse_time_string(time_str)
                if timeout_duration > 0:
                    timeout = time.time() + timeout_duration
                else:
                    return self.get_text('invalid_time', jid=jid, time=time_str)
            text = text[1:]
        
        # تحليل المستوى
        if text and text[0].isdigit():
            level = min(max(int(text[0]), 0), 9)
            text = text[1:]
        
        if not text:
            return self.get_text('missing_args', jid=jid)
        
        # تحليل الإجراء
        acl_cmd = text[0]
        text = text[1:]
        
        if acl_cmd not in self.acl_acts:
            return self.get_text('invalid_action', jid=jid, actions=', '.join(self.acl_acts))
        
        # تحليل نوع المقارنة
        comparison_types = ['sub', '!sub', 'exp', '!exp', 'cexp', '!cexp', '=', '!=', '<', '>', '<=', '>=']
        acl_sub_act = '='
        if text and text[0].lower() in comparison_types:
            acl_sub_act = text[0].lower()
            text = text[1:]
        
        if not text:
            return self.get_text('missing_args', jid=jid)
        
        pattern = text[0].replace('%20', ' ')
        command = ' '.join(text[1:]).replace('%20', ' ') if len(text) > 1 else ''
        
        # التحقق من صحة الأنماط المنتظمة
        if acl_sub_act in ['exp', '!exp', 'cexp', '!cexp']:
            try:
                re.compile(pattern.replace('*', '*?'))
            except re.error:
                return self.get_text('invalid_pattern', jid=jid)
        
        # إنشاء القاعدة
        rule = {
            'action': acl_cmd,
            'type': acl_sub_act,
            'text': pattern,
            'command': command,
            'timeout': timeout,
            'level': level
        }
        
        if is_add:
            self.save_acl_rule(jid, rule)
            action_msg = self.get_text('add_success', jid=jid)
        else:
            self.delete_acl_rule(jid, rule)
            action_msg = self.get_text('delete_success', jid=jid)
        
        # تنسيق الرد
        level_name = self.unlevl.get(level, self.get_text('unknown_level', jid=jid))
        timeout_info = f" [expires: {self.format_time(timeout)}]" if timeout else ""
        
        if silent:
            return self.get_text('executed', jid=jid)
        else:
            return f"{action_msg}: {level_name} | {acl_cmd} {acl_sub_act} {pattern} -> {command}{timeout_info}"

    def acl_clear(self, room, nick):
        """
        🗑️ مسح جميع قواعد ACL للغرفة
        الوظيفة: إزالة جميع القواعد المرتبطة بالغرفة
        """
        # في التنفيذ الحقيقي، استخدم النظام غير المتزامن للتحقق من الصلاحية
        # هذا تنفيذ مبسط للتوافق
        try:
            # محاكاة عملية المسح - استبدل بتنفيذ حقيقي
            rules_count = len(self.get_acl_rules(room))
            
            # مسح القواعد من التخزين
            self.delete_acl_rule(room, {})  # حذف الكل
            
            return self.get_text('clear_success', jid=room, count=rules_count, room=room)
        except Exception as e:
            return self.get_text('clear_error', jid=room, error=str(e))

    # ████████ دوال المساعدة ████████

    def parse_time_string(self, time_str):
        """
        ⏰ تحليل نص الوقت إلى ثوانٍ
        الوظيفة: تحويل نصوص مثل '30s', '5m', '2h' إلى قيم زمنية بالثواني
        """
        time_units = {
            's': 1,
            'm': 60, 
            'h': 3600,
            'd': 86400,
            'w': 604800,
            'M': 2592000,  # 30 يوم
            'y': 31536000  # 365 يوم
        }
        
        if not time_str:
            return 0
            
        unit = time_str[-1]
        value = time_str[:-1]
        
        if unit in time_units and value.isdigit():
            return int(value) * time_units[unit]
        
        return 0

    def format_time(self, timestamp):
        """
        📅 تنسيق الطابع الزمني للعرض
        الوظيفة: تحويل الطوابع الزمنية إلى تنسيق تاريخ ووقت مقروء
        """
        if not timestamp:
            return "never"
        return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')

    def get_acl_rules(self, jid, pattern='%'):
        """
        💾 جلب قواعد ACL من التخزين
        الوظيفة: استرجاع القواعد من قاعدة البيانات مع إمكانية التصفية
        """
        # هذا محاكاة - نفذ تخزين قاعدة بيانات حقيقي
        # في الإنتاج، استخدم استعلام قاعدة بيانات حقيقي
        return []

    def save_acl_rule(self, jid, rule):
        """
        💾 حفظ قاعدة ACL في التخزين
        الوظيفة: تخزين القاعدة الجديدة في قاعدة البيانات
        """
        # هذا محاكاة - نفذ تخزين قاعدة بيانات حقيقي
        pass

    def delete_acl_rule(self, jid, rule_filter):
        """
        🗑️ حذف قاعدة ACL من التخزين
        الوظيفة: إزالة القاعدة من قاعدة البيانات
        """
        # هذا محاكاة - نفذ تخزين قاعدة بيانات حقيقي
        pass

    def show_acl_help(self, room, nick):
        """
        ❓ عرض مساعدة الأوامر
        الوظيفة: تقديم دليل استخدام شامل لأوامر ACL
        """
        help_text = self.get_text('help_title', jid=room, nick=nick) + "\n\n"
        help_text += self.get_text('help_basic', jid=room) + "\n"
        help_text += "`!acl show [pattern]` - Show ACL rules\n"
        help_text += "`!acl clear` - Clear all ACL rules (Moderators and Owners only)\n\n"
        
        help_text += self.get_text('help_management', jid=room) + "\n"
        help_text += "`!acl del [/silent] [level] action type pattern` - Delete rule\n"
        help_text += "`!acl [/time] [/silent] [level] action type pattern command` - Add rule\n\n"
        
        help_text += self.get_text('help_actions', jid=room, actions=', '.join(self.acl_acts)) + "\n"
        help_text += self.get_text('help_types', jid=room) + "\n\n"
        
        help_text += self.get_text('help_examples', jid=room) + "\n"
        help_text += self.get_text('help_example1', jid=room) + "\n"
        help_text += self.get_text('help_example2', jid=room) + "\n"
        help_text += self.get_text('help_example3', jid=room) + "\n\n"
        
        help_text += self.get_text('help_levels', jid=room) + "\n"
        help_text += self.get_text('help_levels_desc', jid=room)
        
        return help_text

    # ████████ دوال التصفية والتنفيذ - تم إصلاحها ████████

    async def filter_messages(self, msg):
        """
        🔍 تصفية الرسائل بناءً على قواعد ACL - إصدار غير متزامن
        الوظيفة: فحص كل رسالة وتطبيق القواعد المناسبة
        """
        if msg['mucnick'] == self.bot.nick:
            return
        
        room = msg['from'].bare
        nick = msg['mucnick']
        user_jid = msg['from'].bare
        message = msg['body']
        
        # استخدام النظام غير المتزامن للحصول على مستوى المستخدم
        try:
            user_level_value = await self.get_user_level_async(room, user_jid, nick)
        except Exception as e:
            print(f"❌ Error getting user level in filter_messages: {e}")
            user_level_value = 0
        
        # جلب قواعد ACL المتعلقة بالرسائل
        rules = self.get_acl_rules(room)
        msg_rules = [r for r in rules if r['action'] in ['msg', 'all'] and (r['level'] == 9 or r['level'] == user_level_value)]
        
        for rule in msg_rules:
            if self.check_rule_match(rule, message, user_jid, nick, user_level_value):
                await self.execute_acl_action(rule, room, nick, user_jid, message)
                break  # تنفيذ أول قاعدة مطابقة فقط

    async def filter_presence(self, presence):
        """
        🔍 تصفية أحداث الحضور/الدخول - إصدار غير متزامن
        الوظيفة: فحص دخول المستخدمين وتطبيق القواعد المناسبة
        """
        if presence['muc']['nick'] == self.bot.nick:
            return
        
        room = self.bot.room
        nick = presence['muc']['nick']
        user_jid = presence['from'].bare
        
        # استخدام النظام غير المتزامن للحصول على مستوى المستخدم
        try:
            user_level_value = await self.get_user_level_async(room, user_jid, nick)
        except Exception as e:
            print(f"❌ Error getting user level in filter_presence: {e}")
            user_level_value = 0
        
        # جلب قواعد ACL المتعلقة بالحضور
        rules = self.get_acl_rules(room)
        pres_rules = [r for r in rules if r['action'].startswith('prs') or r['action'] in ['all', 'nick', 'jid', 'jidfull', 'res']]
        
        for rule in pres_rules:
            if self.check_presence_rule_match(rule, presence, user_jid, nick, user_level_value):
                await self.execute_acl_action(rule, room, nick, user_jid, None)
                break

    def handle_presence_unavailable(self, presence):
        """
        🧹 تنظيف البيانات المؤقتة عند مغادرة المستخدم
        الوظيفة: إزالة البيانات المؤقتة المرتبطة بالمستخدم عند مغادرته
        """
        if presence['muc']['nick'] != self.bot.nick:
            room = self.bot.room
            nick = presence['muc']['nick']
            key = f"{room}/{nick}"
            
            if key in self.acl_ver_tmp:
                del self.acl_ver_tmp[key]
            if key in self.acl_vcard_tmp:
                del self.acl_vcard_tmp[key]

    def check_rule_match(self, rule, text, jid, nick, level):
        """
        ✅ التحقق من تطابق القاعدة مع النص
        الوظيفة: مقارنة النص مع نمط القاعدة باستخدام نوع المقارنة المحدد
        """
        if rule['timeout'] and rule['timeout'] < time.time():
            return False
        
        pattern = rule['text']
        comparison = rule['type']
        
        if comparison in ['exp', '!exp']:
            flags = re.IGNORECASE if comparison == 'exp' else 0
            matches = bool(re.search(pattern.replace('*', '*?'), text, flags))
            return not matches if comparison.startswith('!') else matches
            
        elif comparison in ['cexp', '!cexp']:
            matches = bool(re.search(pattern.replace('*', '*?'), text))
            return not matches if comparison.startswith('!') else matches
            
        elif comparison in ['sub', '!sub']:
            contains = pattern.lower() in text.lower()
            return not contains if comparison.startswith('!') else contains
            
        elif comparison in ['=', '!=']:
            equals = text.lower() == pattern.lower()
            return not equals if comparison.startswith('!') else equals
        
        return False

    def check_presence_rule_match(self, rule, presence, jid, nick, level):
        """
        ✅ التحقق من تطابق القاعدة مع حدث الحضور
        الوظيفة: تطبيق القواعد على أحداث دخول ومغادرة المستخدمين
        """
        if rule['timeout'] and rule['timeout'] < time.time():
            return False
        
        action = rule['action']
        pattern = rule['text']
        comparison = rule['type']
        
        # الحصول على القيمة للمقارنة بناءً على نوع الإجراء
        if action.startswith('prs'):
            value = presence.get('status', '')
        elif action.startswith('nick'):
            value = nick
        elif action == 'jid':
            value = jid.split('/')[0]  # JID الأساسي
        elif action == 'jidfull':
            value = jid
        elif action == 'res':
            value = jid.split('/')[1] if '/' in jid else ''
        else:
            value = ''
        
        return self.check_rule_match(rule, value, jid, nick, level)

    async def execute_acl_action(self, rule, room, nick, jid, message):
        """
        ⚡ تنفيذ إجراء ACL - إصدار غير متزامن
        الوظيفة: تنفيذ الأمر المحدد في القاعدة مع استبدال المتغيرات
        """
        command = rule['command']
        
        if not command:
            return
        
        # استبدال المتغيرات في الأمر
        command = command.replace('${NICK}', nick)
        command = command.replace('${JID}', jid)
        command = command.replace('${SERVER}', jid.split('@')[1] if '@' in jid else '')
        
        # معالجة استخراج التعابير المنتظمة
        if '${EXP}' in command and '${/EXP}' in command and message:
            regex_part = command.split('${EXP}', 1)[1].split('${/EXP}', 1)[0]
            try:
                match = re.search(regex_part, message)
                if match:
                    extracted = match.group(0)
                    command = command.split('${EXP}', 1)[0] + extracted + command.split('${/EXP}', 1)[1]
            except:
                pass
        
        # تنفيذ الأمر
        if command.startswith('!'):
            # محاكاة تنفيذ الأمر - في التنفيذ الحقيقي، استدع نظام الأوامر
            response = self.get_text('acl_action', jid=room, command=command)
            self.bot.send_message(mto=room, mbody=response, mtype='groupchat')

# دالة إعداد البلجن
def setup(bot):
    """دالة إعداد البلجن - مطلوبة من جميع الملحقات"""
    acl_plugin = ACLPlugin()
    return acl_plugin.setup(bot)