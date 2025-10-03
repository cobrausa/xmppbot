# plugins/admin.py
import slixmpp
import asyncio
import time
import sys
import re
from enum import Enum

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

class AdminPlugin:
    """
    Advanced Administration Plugin for MUC Management
    Provides comprehensive admin commands for room management
    """
    
    def __init__(self):
        self.name = "AdminPlugin"
        self.version = "2.0"
        self.description = "Advanced administration and moderation tools"
        self.bot = None
        
        # Temporary storage for muted users
        self.muted_users = {}
        self.banned_users = {}
        
    def setup(self, bot):
        """Plugin setup function"""
        self.bot = bot
        
        print(f"✅ Admin Plugin loaded: {self.name}")
        
        # ✅ تعريف الأوامر للنظام المركزي (الإنجليزية والعربية)
        commands = [
            # English Commands
            (6, 'kick', self.cmd_kick, 1, 'Kick user from room'),
            (6, 'ban', self.cmd_ban, 1, 'Ban user from room'),
            (6, 'unban', self.cmd_unban, 1, 'Unban user from room'),
            (6, 'mute', self.cmd_mute, 1, 'Mute user in room'),
            (6, 'unmute', self.cmd_unmute, 1, 'Unmute user in room'),
            (7, 'promote', self.cmd_promote, 1, 'Promote user to moderator'),
            (7, 'demote', self.cmd_demote, 1, 'Demote user to participant'),
            (9, 'join', self.cmd_join, 1, 'Join new room'),
            (9, 'leave', self.cmd_leave, 0, 'Leave room'),  # ✅ تم إصلاح الخطأ هنا
            (6, 'adm', self.cmd_admin, 0, 'Show admin help'),
            (6, 'mod', self.cmd_mod, 0, 'Show moderators'),
            (6, 'own', self.cmd_owners, 0, 'Show room owners'),
            (6, 'listbans', self.cmd_listbans, 0, 'List banned users'),
            (6, 'listmutes', self.cmd_listmutes, 0, 'List muted users'),
            (0, 'acc', self.cmd_acc, 0, 'Check your access level'),
            
            # Arabic Commands - إضافة الأوامر العربية
            (6, 'طرد', self.cmd_kick_ar, 1, 'طرد مستخدم من الغرفة'),
            (6, 'حظر', self.cmd_ban_ar, 1, 'حظر مستخدم من الغرفة'),
            (6, 'رفع_الحظر', self.cmd_unban_ar, 1, 'رفع الحظر عن مستخدم'),
            (6, 'كتم', self.cmd_mute_ar, 1, 'كتم مستخدم في الغرفة'),
            (6, 'رفع_الكتم', self.cmd_unmute_ar, 1, 'رفع الكتم عن مستخدم'),
            (7, 'ترقية', self.cmd_promote_ar, 1, 'ترقية مستخدم إلى مشرف'),
            (7, 'تنزيل', self.cmd_demote_ar, 1, 'تنزيل مستخدم إلى مشارك'),
            (9, 'انضمام', self.cmd_join_ar, 1, 'الانضمام إلى غرفة جديدة'),
            (9, 'مغادرة', self.cmd_leave_ar, 0, 'مغادرة الغرفة'),
            (6, 'المشرفون', self.cmd_mod_ar, 0, 'عرض المشرفين'),
            (6, 'الملاك', self.cmd_owners_ar, 0, 'عرض ملاك الغرفة'),
            (6, 'المحظورين', self.cmd_listbans_ar, 0, 'عرض المستخدمين المحظورين'),
            (6, 'المكتومين', self.cmd_listmutes_ar, 0, 'عرض المستخدمين المكتومين'),
            (0, 'صلاحياتي', self.cmd_acc_ar, 0, 'التحقق من مستوى صلاحياتك')
        ]
        
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "commands": commands
        }

    # ████████ دوال الأوامر غير المتزامنة (الإنجليزية) ████████

    async def cmd_kick(self, type, jid, nick, text):
        """Kick user from room"""
        args = text.split() if text else []
        return await self.kick_user_async(type, jid, nick, args, 'en')

    async def cmd_ban(self, type, jid, nick, text):
        """Ban user from room"""
        args = text.split() if text else []
        return await self.ban_user_async(type, jid, nick, args, 'en')

    async def cmd_unban(self, type, jid, nick, text):
        """Unban user from room"""
        args = text.split() if text else []
        return await self.unban_user_async(type, jid, nick, args, 'en')

    async def cmd_mute(self, type, jid, nick, text):
        """Mute user in room"""
        args = text.split() if text else []
        return await self.mute_user_async(type, jid, nick, args, 'en')

    async def cmd_unmute(self, type, jid, nick, text):
        """Unmute user in room"""
        args = text.split() if text else []
        return await self.unmute_user_async(type, jid, nick, args, 'en')

    async def cmd_promote(self, type, jid, nick, text):
        """Promote user to moderator"""
        args = text.split() if text else []
        return await self.promote_user_async(type, jid, nick, args, 'en')

    async def cmd_demote(self, type, jid, nick, text):
        """Demote user to participant"""
        args = text.split() if text else []
        return await self.demote_user_async(type, jid, nick, args, 'en')

    async def cmd_join(self, type, jid, nick, text):
        """Join new room"""
        args = text.split() if text else []
        return await self.join_room_async(type, jid, nick, args, 'en')

    async def cmd_leave(self, type, jid, nick, text):
        """Leave room"""
        args = text.split() if text else []
        return await self.leave_room_async(type, jid, nick, args, 'en')

    async def cmd_admin(self, type, jid, nick, text):
        """Show admin help"""
        args = text.split() if text else []
        return self.show_admin_help('en')

    async def cmd_mod(self, type, jid, nick, text):
        """Show moderators"""
        args = text.split() if text else []
        return self.show_moderators(jid, 'en')

    async def cmd_owners(self, type, jid, nick, text):
        """Show room owners"""
        args = text.split() if text else []
        return self.show_owners(jid, 'en')

    async def cmd_listbans(self, type, jid, nick, text):
        """List banned users"""
        args = text.split() if text else []
        return self.list_bans(jid, 'en')

    async def cmd_listmutes(self, type, jid, nick, text):
        """List muted users"""
        args = text.split() if text else []
        return self.list_mutes(jid, 'en')

    async def cmd_acc(self, type, jid, nick, text):
        """Check your access level"""
        return await self.check_access_level_enhanced(type, jid, nick, 'en')

    # ████████ دوال الأوامر غير المتزامنة (العربية) ████████

    async def cmd_kick_ar(self, type, jid, nick, text):
        """طرد مستخدم من الغرفة"""
        args = text.split() if text else []
        return await self.kick_user_async(type, jid, nick, args, 'ar')

    async def cmd_ban_ar(self, type, jid, nick, text):
        """حظر مستخدم من الغرفة"""
        args = text.split() if text else []
        return await self.ban_user_async(type, jid, nick, args, 'ar')

    async def cmd_unban_ar(self, type, jid, nick, text):
        """رفع الحظر عن مستخدم"""
        args = text.split() if text else []
        return await self.unban_user_async(type, jid, nick, args, 'ar')

    async def cmd_mute_ar(self, type, jid, nick, text):
        """كتم مستخدم في الغرفة"""
        args = text.split() if text else []
        return await self.mute_user_async(type, jid, nick, args, 'ar')

    async def cmd_unmute_ar(self, type, jid, nick, text):
        """رفع الكتم عن مستخدم"""
        args = text.split() if text else []
        return await self.unmute_user_async(type, jid, nick, args, 'ar')

    async def cmd_promote_ar(self, type, jid, nick, text):
        """ترقية مستخدم إلى مشرف"""
        args = text.split() if text else []
        return await self.promote_user_async(type, jid, nick, args, 'ar')

    async def cmd_demote_ar(self, type, jid, nick, text):
        """تنزيل مستخدم إلى مشارك"""
        args = text.split() if text else []
        return await self.demote_user_async(type, jid, nick, args, 'ar')

    async def cmd_join_ar(self, type, jid, nick, text):
        """الانضمام إلى غرفة جديدة"""
        args = text.split() if text else []
        return await self.join_room_async(type, jid, nick, args, 'ar')

    async def cmd_leave_ar(self, type, jid, nick, text):
        """مغادرة الغرفة"""
        args = text.split() if text else []
        return await self.leave_room_async(type, jid, nick, args, 'ar')

    async def cmd_admin_ar(self, type, jid, nick, text):
        """عرض مساعدة الإدارة"""
        args = text.split() if text else []
        return self.show_admin_help('ar')

    async def cmd_mod_ar(self, type, jid, nick, text):
        """عرض المشرفين"""
        args = text.split() if text else []
        return self.show_moderators(jid, 'ar')

    async def cmd_owners_ar(self, type, jid, nick, text):
        """عرض ملاك الغرفة"""
        args = text.split() if text else []
        return self.show_owners(jid, 'ar')

    async def cmd_listbans_ar(self, type, jid, nick, text):
        """عرض المستخدمين المحظورين"""
        args = text.split() if text else []
        return self.list_bans(jid, 'ar')

    async def cmd_listmutes_ar(self, type, jid, nick, text):
        """عرض المستخدمين المكتومين"""
        args = text.split() if text else []
        return self.list_mutes(jid, 'ar')

    async def cmd_acc_ar(self, type, jid, nick, text):
        """التحقق من مستوى صلاحياتك"""
        return await self.check_access_level_enhanced(type, jid, nick, 'ar')

    # ████████ دوال التنفيذ غير المتزامنة الجديدة ████████

    async def kick_user_async(self, type, jid, nick, args, lang='en'):
        """Kick user from room (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !kick <nick> [reason]", "❌ الاستخدام: !طرد <الاسم> [السبب]", lang)
        
        target_nick = args[0]
        reason = ' '.join(args[1:]) if len(args) > 1 else self._get_message("Kicked by admin", "تم الطرد بواسطة الإدارة", lang)
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.kick_user(jid, target_nick, reason)
        return self._translate_result(result, lang)

    async def ban_user_async(self, type, jid, nick, args, lang='en'):
        """Ban user from room (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !ban <nick|jid> [reason]", "❌ الاستخدام: !حظر <الاسم|jid> [السبب]", lang)
        
        target = args[0]
        reason = ' '.join(args[1:]) if len(args) > 1 else self._get_message("Banned by admin", "تم الحظر بواسطة الإدارة", lang)
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.ban_user(jid, target, reason)
        return self._translate_result(result, lang)

    async def unban_user_async(self, type, jid, nick, args, lang='en'):
        """Unban user from room (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !unban <jid>", "❌ الاستخدام: !رفع_الحظر <jid>", lang)
        
        target_jid = args[0]
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.unban_user(jid, target_jid)
        return self._translate_result(result, lang)

    async def mute_user_async(self, type, jid, nick, args, lang='en'):
        """Mute user in room (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !mute <nick> [duration in minutes]", "❌ الاستخدام: !كتم <الاسم> [المدة بالدقائق]", lang)
        
        target_nick = args[0]
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.mute_user(jid, target_nick, args[1:])
        return self._translate_result(result, lang)

    async def unmute_user_async(self, type, jid, nick, args, lang='en'):
        """Unmute user in room (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !unmute <nick>", "❌ الاستخدام: !رفع_الكتم <الاسم>", lang)
        
        target_nick = args[0]
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.unmute_user(jid, target_nick)
        return self._translate_result(result, lang)

    async def promote_user_async(self, type, jid, nick, args, lang='en'):
        """Promote user to moderator (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !promote <nick>", "❌ الاستخدام: !ترقية <الاسم>", lang)
        
        target_nick = args[0]
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.promote_user(jid, target_nick)
        return self._translate_result(result, lang)

    async def demote_user_async(self, type, jid, nick, args, lang='en'):
        """Demote user to participant (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !demote <nick>", "❌ الاستخدام: !تنزيل <الاسم>", lang)
        
        target_nick = args[0]
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.demote_user(jid, target_nick)
        return self._translate_result(result, lang)

    async def join_room_async(self, type, jid, nick, args, lang='en'):
        """Join new room (async version)"""
        if len(args) < 1:
            return self._get_message("❌ Usage: !join <room_jid> [nick] [password]", "❌ الاستخدام: !انضمام <معرف_الغرفة> [الاسم] [كلمة_المرور]", lang)
        
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.join_room(args)
        return self._translate_result(result, lang)

    async def leave_room_async(self, type, jid, nick, args, lang='en'):
        """Leave room (async version)"""
        # التحقق من الصلاحيات باستخدام النظام الجديد
        if not await self.has_admin_privileges_async(type, jid, nick):
            return self._get_message("❌ Access denied. Admin privileges required.", "❌ صلاحية مرفوضة. تحتاج صلاحيات إدارية.", lang)
        
        result = self.leave_room(jid, args)
        return self._translate_result(result, lang)

    async def check_access_level_enhanced(self, type, jid, nick, lang='en'):
        """التحقق من مستوى الصلاحية مع دعم الغرف الأخرى"""
        try:
            # استخدام نظام الصلاحيات الجديد
            if hasattr(self.bot, 'access_control'):
                # تحديد نوع الرسالة
                if type == 'groupchat':
                    # في الغرفة، نستخدم النظام المعتمد على megabase مع دعم الغرف الأخرى
                    room = jid.split('/')[0]  # الحصول على JID الغرفة بدون المورد
                    user_real_jid = jid
                    
                    # البحث في megabase أولاً
                    found_in_megabase = False
                    role = "unknown"
                    affiliation = "unknown"
                    
                    for user in self.bot.megabase:
                        if user[0] == room and user[1] == nick:
                            user_real_jid = user[4]
                            role = user[2]
                            affiliation = user[3]
                            found_in_megabase = True
                            break
                    
                    # إذا لم يتم العثور في megabase، جلب المعلومات مباشرة من الغرفة
                    if not found_in_megabase:
                        print(f"🔍 جلب معلومات {nick} مباشرة من الغرفة {room}")
                        try:
                            roster = self.bot.plugin['xep_0045'].get_roster(room)
                            if nick in roster:
                                user_info = roster[nick]
                                role = user_info.get('role', 'unknown')
                                affiliation = user_info.get('affiliation', 'unknown')
                                user_real_jid = user_info.get('jid', jid)
                                print(f"✅ تم العثور على {nick} مباشرة: {role}/{affiliation}")
                            else:
                                print(f"❌ {nick} غير موجود في قائمة مستخدمي {room}")
                        except Exception as e:
                            print(f"❌ خطأ في جلب معلومات {nick} من {room}: {e}")
                    
                    access_level = self.bot.access_control.get_user_access_level(
                        room, user_real_jid, nick
                    )
                    
                    if lang == 'ar':
                        response = f"""
    🔍 **مستوى الصلاحية لـ {nick}**

    **المعلومات الأساسية:**
    • الاسم: {nick}
    • الغرفة: {room}
    • JID: {user_real_jid}
    • الدور: {self._translate_role(role, 'ar')}
    • الصلاحية: {self._translate_affiliation(affiliation, 'ar')}

    **مستوى الصلاحية:**
    • المستوى: {access_level.name} ({access_level.value})
    • الوصف: {self.get_access_level_description(access_level, 'ar')}

    **الصلاحيات:**
    {self.get_permissions_description(access_level, 'ar')}
    """
                    else:
                        response = f"""
    🔍 **Access Level for {nick}**

    **Basic Info:**
    • Nick: {nick}
    • Room: {room}
    • JID: {user_real_jid}
    • Role: {role}
    • Affiliation: {affiliation}

    **Access Level:**
    • Level: {access_level.name} ({access_level.value})
    • Description: {self.get_access_level_description(access_level, 'en')}

    **Permissions:**
    {self.get_permissions_description(access_level, 'en')}
    """
                else:
                    # في الرسائل الخاصة
                    access_level = self.bot.access_control.get_user_access_level(
                        jid, jid, nick
                    )
                    
                    if lang == 'ar':
                        response = f"""
    🔍 **مستوى الصلاحية لـ {nick} (خاص)**

    **المعلومات الأساسية:**
    • JID: {jid}
    • نوع الرسالة: خاص

    **مستوى الصلاحية:**
    • المستوى: {access_level.name} ({access_level.value})
    • الوصف: {self.get_access_level_description(access_level, 'ar')}

    **الصلاحيات:**
    {self.get_permissions_description(access_level, 'ar')}
    """
                    else:
                        response = f"""
    🔍 **Access Level for {nick} (Private)**

    **Basic Info:**
    • JID: {jid}
    • Message Type: Private

    **Access Level:**
    • Level: {access_level.name} ({access_level.value})
    • Description: {self.get_access_level_description(access_level, 'en')}

    **Permissions:**
    {self.get_permissions_description(access_level, 'en')}
    """
                
                return response
            else:
                return self._get_message("❌ Access system not available", "❌ نظام الصلاحيات غير متاح", lang)
                
        except Exception as e:
            return self._get_message(f"❌ Error checking access level: {str(e)}", f"❌ خطأ في التحقق من مستوى الصلاحية: {str(e)}", lang)

    async def check_access_level(self, type, jid, nick, lang='en'):
        """Check user access level"""
        return await self.check_access_level_enhanced(type, jid, nick, lang)

    def get_access_level_description(self, access_level, lang='en'):
        """Get description for access level"""
        if lang == 'ar':
            descriptions = {
                AccessLevel.IGNORED: "المستخدم محظور/مهمل",
                AccessLevel.MINIMAL: "صلاحية محدودة - أوامر أساسية فقط",
                AccessLevel.VISITOR_NONE: "زائر بدون صلاحية",
                AccessLevel.VISITOR_MEMBER: "زائر مع صلاحية عضو", 
                AccessLevel.PARTICIPANT_NONE: "مشارك بدون صلاحية",
                AccessLevel.PARTICIPANT_MEMBER: "مشارك مع صلاحية عضو",
                AccessLevel.MODERATOR_NONE: "مشرف بدون صلاحية",
                AccessLevel.MODERATOR_MEMBER: "مشرف مع صلاحية عضو",
                AccessLevel.MODERATOR_ADMIN: "مشرف مع صلاحية مدير",
                AccessLevel.MODERATOR_OWNER: "مشرف مع صلاحية مالك",
                AccessLevel.BOT_OWNER: "مالك البوت - صلاحية كاملة"
            }
        else:
            descriptions = {
                AccessLevel.IGNORED: "User is ignored/banned",
                AccessLevel.MINIMAL: "Minimal access - basic commands only",
                AccessLevel.VISITOR_NONE: "Visitor with no affiliation",
                AccessLevel.VISITOR_MEMBER: "Visitor with member affiliation", 
                AccessLevel.PARTICIPANT_NONE: "Participant with no affiliation",
                AccessLevel.PARTICIPANT_MEMBER: "Participant with member affiliation",
                AccessLevel.MODERATOR_NONE: "Moderator with no affiliation",
                AccessLevel.MODERATOR_MEMBER: "Moderator with member affiliation",
                AccessLevel.MODERATOR_ADMIN: "Moderator with admin affiliation",
                AccessLevel.MODERATOR_OWNER: "Moderator with owner affiliation",
                AccessLevel.BOT_OWNER: "Bot Owner - Full access"
            }
        return descriptions.get(access_level, self._get_message("Unknown access level", "مستوى صلاحية غير معروف", lang))

    def get_permissions_description(self, access_level, lang='en'):
        """Get permissions description for access level"""
        if lang == 'ar':
            if access_level == AccessLevel.BOT_OWNER:
                return "• ✅ جميع الأوامر\n• ✅ إدارة البوت\n• ✅ إدارة الغرفة\n• ✅ إدارة المستخدمين"
            elif access_level.value >= AccessLevel.MODERATOR_MEMBER.value:
                return "• ✅ معظم أوامر الإدارة\n• ✅ إدارة المستخدمين\n• ❌ إدارة البوت"
            elif access_level.value >= AccessLevel.PARTICIPANT_MEMBER.value:
                return "• ✅ الأوامر الأساسية\n• ❌ أوامر الإدارة\n• ❌ إدارة المستخدمين"
            else:
                return "• ✅ الأوامر الأساسية فقط\n• ❌ أوامر الإدارة\n• ❌ إدارة المستخدمين"
        else:
            if access_level == AccessLevel.BOT_OWNER:
                return "• ✅ All commands\n• ✅ Bot management\n• ✅ Room administration\n• ✅ User management"
            elif access_level.value >= AccessLevel.MODERATOR_MEMBER.value:
                return "• ✅ Most admin commands\n• ✅ User management\n• ❌ Bot management"
            elif access_level.value >= AccessLevel.PARTICIPANT_MEMBER.value:
                return "• ✅ Basic commands\n• ❌ Admin commands\n• ❌ User management"
            else:
                return "• ✅ Basic commands only\n• ❌ Admin commands\n• ❌ User management"

    async def has_admin_privileges_async(self, type, user_jid, user_nick):
        """Check if user has admin privileges using new access system"""
        try:
            if not hasattr(self.bot, 'access_control'):
                return False
                
            # تحديد نوع الرسالة
            if type == 'groupchat':
                room = self.bot.room
            else:
                room = user_jid  # في الرسائل الخاصة
            
            # الحصول على مستوى الصلاحية باستخدام النظام الجديد
            access_level = await self.bot.access_control.get_user_access_level_async(
                room, user_jid, user_nick
            )
            
            # MODERATOR_MEMBER (6) فما فوق يملك صلاحيات إدارية
            return access_level.value >= AccessLevel.MODERATOR_MEMBER.value
            
        except Exception as e:
            print(f"❌ Error in has_admin_privileges_async: {e}")
            return False

    # ████████ دوال المساعدة للترجمة ████████

    def _get_message(self, english_text, arabic_text, lang='en'):
        """Get message in appropriate language"""
        return arabic_text if lang == 'ar' else english_text

    def _translate_result(self, result, lang='en'):
        """Translate common result messages"""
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
                "left": "غادر"
            }
            
            for eng, arb in translations.items():
                result = result.replace(eng, arb)
        
        return result

    def _translate_role(self, role, lang='en'):
        """Translate role names"""
        if lang == 'ar':
            translations = {
                'moderator': 'مشرف',
                'participant': 'مشارك',
                'visitor': 'زائر',
                'none': 'لا شيء',
                'unknown': 'غير معروف'
            }
            return translations.get(role, role)
        return role

    def _translate_affiliation(self, affiliation, lang='en'):
        """Translate affiliation names"""
        if lang == 'ar':
            translations = {
                'owner': 'مالك',
                'admin': 'مدير',
                'member': 'عضو',
                'none': 'لا شيء',
                'outcast': 'مطرود',
                'unknown': 'غير معروف'
            }
            return translations.get(affiliation, affiliation)
        return affiliation

    # ████████ دوال التنفيذ الأساسية (تبقى كما هي) ████████

    def has_admin_privileges(self, user_jid, user_nick, room):
        """Check if user has admin privileges"""
        try:
            if not hasattr(self.bot, 'access_control'):
                return False
                
            # الحصول على مستوى الصلاحية باستخدام النظام الجديد
            access_level = self.bot.access_control.get_user_access_level(
                room, user_jid, user_nick
            )
            
            # MODERATOR_MEMBER (6) فما فوق يملك صلاحيات إدارية
            return access_level.value >= AccessLevel.MODERATOR_MEMBER.value
            
        except Exception:
            return False

    def kick_user(self, room, nick, reason):
        """Kick user from room"""
        try:
            # Use XEP-0045 to kick user
            self.bot.plugin['xep_0045'].kick(nick, room, reason=reason)
            return f"✅ Kicked {nick} from room: {reason}"
        except Exception as e:
            return f"❌ Failed to kick {nick}: {str(e)}"

    def ban_user(self, room, target, reason):
        """Ban user from room"""
        try:
            # Check if target is a JID or nickname
            if '@' in target:
                # Target is a JID
                self.bot.plugin['xep_0045'].ban(target, room, reason=reason)
                self.banned_users[target] = {'room': room, 'time': time.time(), 'reason': reason}
                return f"✅ Banned JID {target} from room: {reason}"
            else:
                # Target is a nickname - need to get JID first
                roster = self.bot.plugin['xep_0045'].get_roster(room)
                if target in roster:
                    jid = roster[target].get('jid', '')
                    if jid:
                        self.bot.plugin['xep_0045'].ban(jid, room, reason=reason)
                        self.banned_users[jid] = {'room': room, 'time': time.time(), 'reason': reason}
                        return f"✅ Banned {target} ({jid}) from room: {reason}"
                    else:
                        return f"❌ Could not find JID for {target}"
                else:
                    return f"❌ User {target} not found in room"
                    
        except Exception as e:
            return f"❌ Failed to ban {target}: {str(e)}"

    def unban_user(self, room, jid):
        """Unban user from room"""
        try:
            self.bot.plugin['xep_0045'].unban(jid, room)
            if jid in self.banned_users:
                del self.banned_users[jid]
            return f"✅ Unbanned {jid} from room"
        except Exception as e:
            return f"❌ Failed to unban {jid}: {str(e)}"

    def mute_user(self, room, nick, args):
        """Mute user in room (set role to visitor)"""
        duration = int(args[0]) if len(args) > 0 and args[0].isdigit() else 60
        
        try:
            # Set role to visitor (muted)
            self.bot.plugin['xep_0045'].set_role(nick, 'visitor', room=room)
            
            # Store mute information
            mute_key = f"{room}/{nick}"
            self.muted_users[mute_key] = {
                'time': time.time(),
                'duration': duration * 60,  # Convert to seconds
                'original_role': 'participant'  # Assume original role
            }
            
            return f"✅ Muted {nick} for {duration} minutes"
        except Exception as e:
            return f"❌ Failed to mute {nick}: {str(e)}"

    def unmute_user(self, room, nick):
        """Unmute user in room (restore original role)"""
        mute_key = f"{room}/{nick}"
        
        try:
            if mute_key in self.muted_users:
                original_role = self.muted_users[mute_key].get('original_role', 'participant')
                self.bot.plugin['xep_0045'].set_role(nick, original_role, room=room)
                del self.muted_users[mute_key]
                return f"✅ Unmuted {nick}"
            else:
                # Try to unmute anyway
                self.bot.plugin['xep_0045'].set_role(nick, 'participant', room=room)
                return f"✅ Unmuted {nick} (set to participant)"
        except Exception as e:
            return f"❌ Failed to unmute {nick}: {str(e)}"

    def join_room(self, args):
        """Join new room"""
        room_jid = args[0]
        nick = args[1] if len(args) > 1 else self.bot.nick
        password = args[2] if len(args) > 2 else None
        
        try:
            if password:
                self.bot.plugin['xep_0045'].join_muc(room_jid, nick, password=password)
            else:
                self.bot.plugin['xep_0045'].join_muc(room_jid, nick)
            
            # Add to conference database if available
            if hasattr(self.bot, 'db') and self.bot.db:
                self.bot.db.execute(
                    'INSERT OR REPLACE INTO conference (room, password) VALUES (?, ?)',
                    (room_jid, password or '')
                )
                self.bot.db.commit()
            
            return f"✅ Joined room: {room_jid} as {nick}"
        except Exception as e:
            return f"❌ Failed to join room {room_jid}: {str(e)}"

    def leave_room(self, current_room, args):
        """Leave room"""
        if len(args) < 1:
            room_jid = current_room
        else:
            room_jid = args[0]
        
        try:
            # Leave the room
            self.bot.plugin['xep_0045'].leave_muc(room_jid, self.bot.nick)
            
            # Remove from conference database if available
            if hasattr(self.bot, 'db') and self.bot.db:
                self.bot.db.execute(
                    'DELETE FROM conference WHERE room = ?',
                    (room_jid,)
                )
                self.bot.db.commit()
            
            return f"✅ Left room: {room_jid}"
        except Exception as e:
            return f"❌ Failed to leave room {room_jid}: {str(e)}"

    def promote_user(self, room, nick):
        """Promote user to moderator"""
        try:
            # Set role to moderator
            self.bot.plugin['xep_0045'].set_role(nick, 'moderator', room=room)
            return f"✅ Promoted {nick} to moderator"
        except Exception as e:
            return f"❌ Failed to promote {nick}: {str(e)}"

    def demote_user(self, room, nick):
        """Demote user to participant"""
        try:
            # Set role to participant
            self.bot.plugin['xep_0045'].set_role(nick, 'participant', room=room)
            return f"✅ Demoted {nick} to participant"
        except Exception as e:
            return f"❌ Failed to demote {nick}: {str(e)}"

    def show_admin_help(self, lang='en'):
        """Show admin command help"""
        if lang == 'ar':
            help_text = """
🔧 **أوامر الإدارة:**

**إدارة المستخدمين (المستوى 6+):**
`!طرد <الاسم> [السبب]` - طرد مستخدم من الغرفة
`!حظر <الاسم|jid> [السبب]` - حظر مستخدم من الغرفة  
`!رفع_الحظر <jid>` - رفع الحظر عن مستخدم
`!كتم <الاسم> [المدة]` - كتم مستخدم (بالدقائق)
`!رفع_الكتم <الاسم>` - رفع الكتم عن مستخدم

**الترقية (المستوى 7+):**
`!ترقية <الاسم>` - ترقية إلى مشرف
`!تنزيل <الاسم>` - تنزيل إلى مشارك

**إدارة البوت (المستوى 9 - للملاك فقط):**
`!انضمام <الغرفة> [الاسم] [كلمة_المرور]` - الانضمام إلى غرفة جديدة
`!مغادرة [الغرفة]` - مغادرة الغرفة

**المعلومات (المستوى 6+):**
`!المشرفون` - عرض المشرفين
`!الملاك` - عرض ملاك الغرفة
`!المحظورين` - عرض المستخدمين المحظورين
`!المكتومين` - عرض المستخدمين المكتومين
`!إدارة` - هذه المساعدة

**التحكم في الصلاحيات:**
`!صلاحياتي` - التحقق من مستوى صلاحياتك وأذوناتك

**ملاحظة:** يمكنك استخدام الأوامر الإنجليزية أيضاً مثل !kick بدلاً من !طرد
            """
        else:
            help_text = """
🔧 **Admin Commands:**

**User Management (Level 6+):**
`!kick <nick> [reason]` - Kick user from room
`!ban <nick|jid> [reason]` - Ban user from room  
`!unban <jid>` - Unban user from room
`!mute <nick> [duration]` - Mute user (minutes)
`!unmute <nick>` - Unmute user

**Promotion (Level 7+):**
`!promote <nick>` - Promote to moderator
`!demote <nick>` - Demote to participant

**Bot Management (Level 9 - Bot Owners only):**
`!join <room> [nick] [password]` - Join new room
`!leave [room]` - Leave room

**Information (Level 6+):**
`!mod` - Show moderators
`!owners` - Show room owners
`!listbans` - List banned users
`!listmutes` - List muted users
`!admin` - This help

**Access Control:**
`!acc` - Check your access level and permissions

**Note:** You can also use Arabic commands like !طرد instead of !kick
            """
        return help_text

    def show_moderators(self, room, lang='en'):
        """Show moderators in room"""
        try:
            roster = self.bot.plugin['xep_0045'].get_roster(room)
            moderators = []
            
            for nick, info in roster.items():
                role = info.get('role', '')
                if role == 'moderator':
                    moderators.append(nick)
            
            if moderators:
                if lang == 'ar':
                    return f"👮 المشرفون في {room}: {', '.join(moderators)}"
                else:
                    return f"👮 Moderators in {room}: {', '.join(moderators)}"
            else:
                if lang == 'ar':
                    return f"ℹ️ لا يوجد مشرفون في {room}"
                else:
                    return f"ℹ️ No moderators in {room}"
        except Exception as e:
            if lang == 'ar':
                return f"❌ فشل في جلب المشرفين: {str(e)}"
            else:
                return f"❌ Failed to get moderators: {str(e)}"

    def show_owners(self, room, lang='en'):
        """Show room owners"""
        try:
            roster = self.bot.plugin['xep_0045'].get_roster(room)
            owners = []
            
            for nick, info in roster.items():
                affiliation = info.get('affiliation', '')
                if affiliation == 'owner':
                    owners.append(nick)
            
            if owners:
                if lang == 'ar':
                    return f"👑 الملاك في {room}: {', '.join(owners)}"
                else:
                    return f"👑 Owners in {room}: {', '.join(owners)}"
            else:
                if lang == 'ar':
                    return f"ℹ️ لا يوجد ملاك في {room}"
                else:
                    return f"ℹ️ No owners in {room}"
        except Exception as e:
            if lang == 'ar':
                return f"❌ فشل في جلب الملاك: {str(e)}"
            else:
                return f"❌ Failed to get owners: {str(e)}"

    def list_bans(self, room, lang='en'):
        """List banned users for room"""
        try:
            room_bans = [jid for jid, info in self.banned_users.items() if info['room'] == room]
            
            if room_bans:
                ban_list = "\n".join([f"• {jid}" for jid in room_bans])
                if lang == 'ar':
                    return f"🚫 المستخدمون المحظورون في {room}:\n{ban_list}"
                else:
                    return f"🚫 Banned users in {room}:\n{ban_list}"
            else:
                if lang == 'ar':
                    return f"ℹ️ لا يوجد مستخدمون محظورون في {room}"
                else:
                    return f"ℹ️ No banned users in {room}"
        except Exception as e:
            if lang == 'ar':
                return f"❌ فشل في عرض المحظورين: {str(e)}"
            else:
                return f"❌ Failed to list bans: {str(e)}"

    def list_mutes(self, room, lang='en'):
        """List muted users in room"""
        try:
            room_mutes = [key.split('/')[1] for key in self.muted_users.keys() if key.startswith(f"{room}/")]
            
            if room_mutes:
                mute_list = "\n".join([f"• {nick}" for nick in room_mutes])
                if lang == 'ar':
                    return f"🔇 المستخدمون المكتومون في {room}:\n{mute_list}"
                else:
                    return f"🔇 Muted users in {room}:\n{mute_list}"
            else:
                if lang == 'ar':
                    return f"ℹ️ لا يوجد مستخدمون مكتومون في {room}"
                else:
                    return f"ℹ️ No muted users in {room}"
        except Exception as e:
            if lang == 'ar':
                return f"❌ فشل في عرض المكتومين: {str(e)}"
            else:
                return f"❌ Failed to list mutes: {str(e)}"

    def cleanup_expired_mutes(self):
        """Clean up expired mutes (should be called periodically)"""
        current_time = time.time()
        expired_mutes = []
        
        for mute_key, mute_info in self.muted_users.items():
            if current_time - mute_info['time'] > mute_info['duration']:
                expired_mutes.append(mute_key)
        
        for mute_key in expired_mutes:
            room, nick = mute_key.split('/')
            try:
                self.bot.plugin['xep_0045'].set_role(nick, 'participant', room=room)
                del self.muted_users[mute_key]
            except:
                pass

def setup(bot):
    plugin = AdminPlugin()
    return plugin.setup(bot)