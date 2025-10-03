# plugins/ai_plugin.py
import google.generativeai as genai
import random
import os
import sys
import importlib.util
import asyncio

class AIPlugin:
    """
    AI Plugin using Google Gemini
    Modified to use setup() instead of initialize()
    """
    
    def __init__(self):
        self.name = "AiPlugin"
        self.version = "2.0"
        self.description = "AI integration using Google Gemini"
        
        # API Key - يمكن تغييره من config.py لاحقاً
        self.api_key = "AIzaSyBVvrFixx2qAg_MyQ-oIp1RPxn_faK2Lb0"
        
        # تهيئة Gemini
        genai.configure(api_key=self.api_key)
        
        # النماذج المتاحة
        self.available_models = {
            '1.5': 'gemini-1.5-flash',
            '2.5': 'gemini-2.0-flash-exp',
            'pro': 'gemini-1.5-pro'
        }
        
        self.model_name = '2.5'
        self.model = genai.GenerativeModel(self.available_models[self.model_name])
        
        # سجل المحادثات
        self.conversations = {}
        self.bot = None
        
    def setup(self, bot):
        """Plugin setup function - required for all plugins"""
        self.bot = bot
        
        # Register command handlers
        bot.add_event_handler("groupchat_message", self.handle_ai_commands)
        bot.add_event_handler("message", self.handle_private_ai_commands)
        
        print(f"✅ AI Plugin loaded: {self.name}")
        print(f"🤖 Model: {self.available_models[self.model_name]}")
        
        # تعريف الأوامر المحدثة (إنجليزية وعربية)
        commands = [
            (1, 'ai', self.cmd_ai, 1, 'Chat with AI - محادثة مع الذكاء الاصطناعي'),
            (1, 'ask', self.cmd_ask, 1, 'Ask AI a question - سؤال للذكاء الاصطناعي'),
            (1, 'translate', self.cmd_translate, 1, 'Translate text - ترجمة نص'),
            (1, 'write', self.cmd_write, 1, 'Write content - كتابة محتوى'),
            (1, 'code', self.cmd_code, 1, 'Generate code - توليد كود'),
            (1, 'clear', self.cmd_clear, 0, 'Clear conversation - مسح المحادثة'),
            (1, 'aimodel', self.cmd_aimodel, 1, 'Change AI model - تغيير النموذج'),
            (1, 'models', self.cmd_models, 0, 'List AI models - عرض النماذج'),
            (1, 'summarize', self.cmd_summarize, 1, 'Summarize text - تلخيص نص'),
            (1, 'explain', self.cmd_explain, 1, 'Explain concept - شرح مفهوم'),
            # الأوامر العربية
            (1, 'ذكي', self.cmd_ai, 1, 'محادثة مع الذكاء الاصطناعي - Chat with AI'),
            (1, 'اسأل', self.cmd_ask, 1, 'سؤال للذكاء الاصطناعي - Ask AI'),
            (1, 'ترجم', self.cmd_translate, 1, 'ترجمة نص - Translate text'),
            (1, 'اكتب', self.cmd_write, 1, 'كتابة محتوى - Write content'),
            (1, 'كود', self.cmd_code, 1, 'توليد كود - Generate code'),
            (1, 'امسح', self.cmd_clear, 0, 'مسح المحادثة - Clear conversation'),
            (1, 'نموذج', self.cmd_aimodel, 1, 'تغيير النموذج - Change AI model'),
            (1, 'نماذج', self.cmd_models, 0, 'عرض النماذج - List AI models'),
            (1, 'لخص', self.cmd_summarize, 1, 'تلخيص نص - Summarize text'),
            (1, 'اشرح', self.cmd_explain, 1, 'شرح مفهوم - Explain concept')
        ]
        
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "commands": commands
        }

    async def cmd_ai(self, type, jid, nick, text):
        """AI chat command"""
        args = text.split() if text else []
        return await self.chat_with_ai(type, jid, nick, args)

    async def cmd_ask(self, type, jid, nick, text):
        """Ask AI"""
        args = text.split() if text else []
        return await self.ask_ai(type, jid, nick, args)

    async def cmd_translate(self, type, jid, nick, text):
        """Translate text"""
        args = text.split() if text else []
        return await self.translate_text(type, jid, nick, args)

    async def cmd_write(self, type, jid, nick, text):
        """Write content"""
        args = text.split() if text else []
        return await self.write_content(type, jid, nick, args)

    async def cmd_code(self, type, jid, nick, text):
        """Generate code"""
        args = text.split() if text else []
        return await self.generate_code(type, jid, nick, args)

    async def cmd_clear(self, type, jid, nick, text):
        """Clear conversation"""
        args = text.split() if text else []
        return await self.clear_conversation(type, jid, nick, args)

    async def cmd_aimodel(self, type, jid, nick, text):
        """Change AI model"""
        args = text.split() if text else []
        return await self.change_model(type, jid, nick, args)

    async def cmd_models(self, type, jid, nick, text):
        """List AI models"""
        args = text.split() if text else []
        return await self.list_models(type, jid, nick, args)

    async def cmd_summarize(self, type, jid, nick, text):
        """Summarize text"""
        args = text.split() if text else []
        return await self.summarize_text(type, jid, nick, args)

    async def cmd_explain(self, type, jid, nick, text):
        """Explain concept"""
        args = text.split() if text else []
        return await self.explain_concept(type, jid, nick, args)

    async def handle_ai_commands(self, msg):
        """Handle AI commands in groupchat"""
        if msg['mucnick'] != self.bot.nick and msg['body'].startswith('!'):
            command = msg['body'][1:].split()[0].lower()
            
            # الأوامر الإنجليزية والعربية
            english_commands = ['ai', 'ask', 'translate', 'write', 'code', 'clear', 'aimodel', 'models', 'summarize', 'explain']
            arabic_commands = ['ذكي', 'اسأل', 'ترجم', 'اكتب', 'كود', 'امسح', 'نموذج', 'نماذج', 'لخص', 'اشرح']
            
            if command in english_commands + arabic_commands:
                await self.process_ai_command(msg, command)
    
    async def handle_private_ai_commands(self, msg):
        """Handle AI commands in private messages"""
        if msg['type'] == 'chat' and msg['body'].startswith('!'):
            command = msg['body'][1:].split()[0].lower()
            
            # الأوامر الإنجليزية والعربية
            english_commands = ['ai', 'ask', 'translate', 'write', 'code', 'clear', 'aimodel', 'models', 'summarize', 'explain']
            arabic_commands = ['ذكي', 'اسأل', 'ترجم', 'اكتب', 'كود', 'امسح', 'نموذج', 'نماذج', 'لخص', 'اشرح']
            
            if command in english_commands + arabic_commands:
                await self.process_ai_command(msg, command, is_private=True)

    async def process_ai_command(self, msg, command, is_private=False):
        """Process AI commands"""
        try:
            parts = msg['body'].split()
            args = parts[1:] if len(parts) > 1 else []
            
            # استخراج المعاملات من الرسالة
            msg_type = msg['type']
            jid = msg['from'].bare
            nick = msg['mucnick'] if 'mucnick' in msg else msg['from'].resource
            
            response = ""
            
            # تعيين الأوامر العربية على دوالها المناظرة
            command_map = {
                'ذكي': 'ai',
                'اسأل': 'ask', 
                'ترجم': 'translate',
                'اكتب': 'write',
                'كود': 'code',
                'امسح': 'clear',
                'نموذج': 'aimodel',
                'نماذج': 'models',
                'لخص': 'summarize',
                'اشرح': 'explain'
            }
            
            # تحويل الأمر العربي إلى إنجليزي إذا كان عربي
            actual_command = command_map.get(command, command)
            
            if actual_command == 'ai':
                response = await self.chat_with_ai(msg_type, jid, nick, args)
            elif actual_command == 'ask':
                response = await self.ask_ai(msg_type, jid, nick, args)
            elif actual_command == 'translate':
                response = await self.translate_text(msg_type, jid, nick, args)
            elif actual_command == 'write':
                response = await self.write_content(msg_type, jid, nick, args)
            elif actual_command == 'code':
                response = await self.generate_code(msg_type, jid, nick, args)
            elif actual_command == 'clear':
                response = await self.clear_conversation(msg_type, jid, nick, args)
            elif actual_command == 'aimodel':
                response = await self.change_model(msg_type, jid, nick, args)
            elif actual_command == 'models':
                response = await self.list_models(msg_type, jid, nick, args)
            elif actual_command == 'summarize':
                response = await self.summarize_text(msg_type, jid, nick, args)
            elif actual_command == 'explain':
                response = await self.explain_concept(msg_type, jid, nick, args)
            else:
                response = "❌ Unknown AI command - أمر غير معروف"
            
            # Send response
            if is_private:
                self.bot.send_message(mto=msg['from'].bare, mbody=response, mtype='chat')
            else:
                self.bot.send_message(mto=msg['from'].bare, mbody=response, mtype='groupchat')
                
        except Exception as e:
            error_msg = f"❌ Error processing AI command - خطأ في معالجة الأمر: {str(e)}"
            if is_private:
                self.bot.send_message(mto=msg['from'].bare, mbody=error_msg, mtype='chat')
            else:
                self.bot.send_message(mto=msg['from'].bare, mbody=error_msg, mtype='groupchat')

    async def call_gemini_api(self, prompt, temperature=0.7):
        """استدعاء API Gemini"""
        try:
            # استخدام asyncio لتشغيل API call في thread منفصل
            response = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: self.model.generate_content(
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=temperature,
                        max_output_tokens=2000,
                    )
                )
            )
            
            if response.text:
                return response.text
            else:
                return "❌ لم يتم الحصول على رد من الذكاء الاصطناعي - No response from AI"
                
        except Exception as e:
            error_msg = str(e)
            if "API_KEY" in error_msg:
                return "❌ مفتاح API غير صالح. يرجى تحديث المفتاح في config.py - Invalid API key"
            elif "quota" in error_msg.lower():
                return "❌ تم تجاوز الحصة المسموحة للاستخدام - Quota exceeded"
            elif "429" in error_msg:
                return "⏰ تم تجاوز معدل الطلبات المسموح به - Rate limit exceeded"
            else:
                return f"❌ خطأ في الاتصال - Connection error: {error_msg}"
    
    def get_conversation_history(self, user_id):
        """الحصول على سجل محادثة المستخدم"""
        if user_id not in self.conversations:
            # Use English by default since we don't have bot.language in this version
            self.conversations[user_id] = [
                "You are a smart assistant in an XMPP chat bot. Be helpful, friendly, and provide concise responses suitable for group chat. Use English in your responses unless asked otherwise."
            ]
        
        return self.conversations[user_id]
    
    async def chat_with_ai(self, type, jid, nick, args):
        """محادثة مع الذكاء الاصطناعي"""
        if len(args) < 1:
            return "❌ Usage: !ai [your message] - الاستخدام: !ذكي [رسالتك]"
        
        user_input = " ".join(args)
        user_id = jid
        
        # الحصول على سجل المحادثة
        conversation_history = self.get_conversation_history(user_id)
        
        # بناء المحادثة الكاملة
        full_conversation = "\n".join(conversation_history) + f"\nUser: {user_input}\nAssistant:"
        
        # استدعاء API
        response = await self.call_gemini_api(full_conversation)
        
        if response.startswith("❌") or response.startswith("⏰"):
            return response
        
        # تحديث سجل المحادثة
        conversation_history.append(f"User: {user_input}")
        conversation_history.append(f"Assistant: {response}")
        
        # الحفاظ على طول معقول للمحادثة
        if len(conversation_history) > 20:
            conversation_history = conversation_history[:1] + conversation_history[-19:]
        
        self.conversations[user_id] = conversation_history
        
        return f"🤖 {response}"
    
    async def ask_ai(self, type, jid, nick, args):
        """سؤال مباشر للذكاء الاصطناعي"""
        if len(args) < 1:
            return "❌ Usage: !ask [your question] - الاستخدام: !اسأل [سؤالك]"
        
        question = " ".join(args)
        prompt = f"Answer this question with a concise and helpful response: {question}"
        
        response = await self.call_gemini_api(prompt, temperature=0.3)
        
        if response.startswith("❌") or response.startswith("⏰"):
            return response
        
        return f"🤖 {response}"
    
    async def translate_text(self, type, jid, nick, args):
        """ترجمة نص"""
        if len(args) < 1:
            return "❌ Usage: !translate [text] - الاستخدام: !ترجم [النص]"
        
        text = " ".join(args)
        prompt = f"Translate the following text to Arabic accurately: {text}"
        
        response = await self.call_gemini_api(prompt, temperature=0.1)
        
        if response.startswith("❌") or response.startswith("⏰"):
            return response
        
        return f"🌐 Translation - الترجمة: {response}"
    
    async def write_content(self, type, jid, nick, args):
        """كتابة محتوى"""
        if len(args) < 1:
            return "❌ Usage: !write [topic] - الاستخدام: !اكتب [الموضوع]"
        
        topic = " ".join(args)
        prompt = f"Write useful and organized content about: {topic}"
        
        response = await self.call_gemini_api(prompt)
        
        if response.startswith("❌") or response.startswith("⏰"):
            return response
        
        return f"📝 {response}"
    
    async def generate_code(self, type, jid, nick, args):
        """توليد كود برمجي"""
        if len(args) < 1:
            return "❌ Usage: !code [description] - الاستخدام: !كود [الوصف]"
        
        description = " ".join(args)
        prompt = f"Write code for: {description}. Provide the code with a brief explanation."
        
        response = await self.call_gemini_api(prompt, temperature=0.2)
        
        if response.startswith("❌") or response.startswith("⏰"):
            return response
        
        return f"💻 Code - الكود:\n{response}"
    
    async def clear_conversation(self, type, jid, nick, args):
        """مسح سجل المحادثة"""
        user_id = jid
        
        if user_id in self.conversations:
            del self.conversations[user_id]
            return "🗑️ Conversation history cleared - تم مسح سجل المحادثة"
        else:
            return "ℹ️ No conversation history to clear - لا يوجد سجل محادثة لمسحه"
    
    async def change_model(self, type, jid, nick, args):
        """تغيير نموذج الذكاء الاصطناعي"""
        if len(args) < 1:
            current_model = self.available_models[self.model_name]
            return f"❌ Usage: !aimodel [1.5/2.5/pro] - الاستخدام: !نموذج [1.5/2.5/pro]\nCurrent model - النموذج الحالي: {current_model}"
        
        new_model = args[0].lower()
        
        if new_model in self.available_models:
            try:
                self.model_name = new_model
                self.model = genai.GenerativeModel(self.available_models[new_model])
                model_display_name = self.available_models[new_model]
                return f"🔄 Model changed to - تم تغيير النموذج إلى: {model_display_name}"
                    
            except Exception as e:
                return f"❌ Error changing model - خطأ في تغيير النموذج: {str(e)}"
        else:
            available = "/".join(self.available_models.keys())
            return f"❌ Model not supported - النموذج غير مدعوم. Available models - النماذج المتاحة: {available}"
    
    async def list_models(self, type, jid, nick, args):
        """عرض النماذج المتاحة"""
        current_model = self.available_models[self.model_name]
        
        response = "🤖 **Available Models - النماذج المتاحة:**\n"
        for key, model in self.available_models.items():
            status = " (🟢 current - حالي)" if key == self.model_name else ""
            response += f"• {key}: {model}{status}\n"
        response += f"\n💡 Usage: !aimodel [model name] - الاستخدام: !نموذج [اسم النموذج]"
        
        return response

    async def summarize_text(self, type, jid, nick, args):
        """تلخيص النص"""
        if len(args) < 1:
            return "❌ Usage: !summarize [text] - الاستخدام: !لخص [النص]"
        
        text = " ".join(args)
        prompt = f"Summarize the following text concisely and clearly: {text}"
        
        response = await self.call_gemini_api(prompt, temperature=0.2)
        
        if response.startswith("❌") or response.startswith("⏰"):
            return response
        
        return f"📄 Summary - الملخص:\n{response}"

    async def explain_concept(self, type, jid, nick, args):
        """شرح مفهوم"""
        if len(args) < 1:
            return "❌ Usage: !explain [concept] - الاستخدام: !اشرح [المفهوم]"
        
        concept = " ".join(args)
        prompt = f"Explain the following concept in a clear and easy-to-understand way: {concept}"
        
        response = await self.call_gemini_api(prompt, temperature=0.3)
        
        if response.startswith("❌") or response.startswith("⏰"):
            return response
        
        return f"📚 Explanation - الشرح:\n{response}"

def setup(bot):
    plugin = AIPlugin()
    return plugin.setup(bot)