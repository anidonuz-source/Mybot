import platform
import time
from datetime import datetime
from telethon import events

class HelperModule:
    strings = {"name": "helper"}
    
    def __init__(self):
        self.client = None
        self.start_time = time.time()
    
    async def client_ready(self, client, db):
        self.client = client
    
    async def helpcmd(self, message):
        """Yordam menyusi: .help"""
        help_text = f"""
╔══════════════════════════╗
║   🛠 HULLAS USERBOT      ║
║     YORDAM MENYUSI       ║
╠══════════════════════════╣
║ **📍 Asosiy komandalar:**
║ • `.help` - Bu menyu
║ • `.ping` - Bot tezligi
║ • `.id` - Akkaunt ma'lumoti
║
║ **👥 Guruh komandalari:**
║ • `.tagall [text]` - Barchani tag qilish
║ • `.clear` - Xabarlarni o'chirish
║
║ **📱 Kontakt komandalari:**
║ • `.condel` - Kontaktlarni o'chirish
║
║ **🖼 Media komandalari:**
║ • `.q` - Quote yaratish
║ • `.fq` - Fake quote
║
║ **⚙️ Tizim:**
║ • Python: {platform.python_version()}
║ • Uptime: {self._get_uptime()}
║ • Sana: {datetime.now().strftime('%Y-%m-%d')}
╚══════════════════════════╝

📞 **Aloqa:** @Ybanbek
💾 **Versiya:** Hullas v2.1
        """
        await message.edit(help_text, parse_mode='markdown')
    
    async def pingcmd(self, message):
        """Ping test: .ping"""
        start = time.time()
        msg = await message.edit("🏓 **Ping test...**")
        end = time.time()
        
        ping_time = round((end - start) * 1000, 2)
        
        result = f"""
╔══════════════════════╗
║   📊 PING TEST       ║
╠══════════════════════╣
║ 🏓 **Ping:** `{ping_time}ms`
║ ⚡ **Tezlik:** {'Yuqori' if ping_time < 500 else 'O\'rtacha'}
║ 📅 **Uptime:** {self._get_uptime()}
║ 💻 **CPU:** {platform.processor()}
║ 🐍 **Python:** {platform.python_version()}
╚══════════════════════╝
        """
        await msg.edit(result, parse_mode='markdown')
    
    def _get_uptime(self):
        """Uptime hisoblash"""
        uptime = time.time() - self.start_time
        hours, remainder = divmod(int(uptime), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours}soat {minutes}min {seconds}sek"