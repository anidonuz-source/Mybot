#import time
from telethon import events, types
from datetime import datetime

class IdInfoModule:
    strings = {"name": "idinfo"}
    
    def __init__(self):
        self.client = None
    
    async def client_ready(self, client, db):
        self.client = client
    
    async def idcmd(self, message):
        """Akkaunt ma'lumotlari: .id"""
        try:
            me = await self.client.get_me()
            
            # Foto olish
            photo = await self.client.download_profile_photo("me", bytes)
            photo_info = "✅ Profil fotosi bor" if photo else "❌ Profil fotosi yo'q"
            
            # Premium status
            premium = "✅ Premium" if me.premium else "❌ Premium emas"
            
            # Bot status
            bot = "✅ Bot" if me.bot else "❌ Bot emas"
            
            # Qo'shilgan sana
            join_date = "Noma'lum"
            if hasattr(me, 'status'):
                if hasattr(me.status, 'was_online'):
                    join_date = me.status.was_online.strftime("%Y-%m-%d %H:%M:%S")
            
            # Formatted result
            result = f"""
╔════════════════════════╗
║    👤 USER INFO        ║
╠════════════════════════╣
║ 🔹 **ID:** `{me.id}`
║ 🔸 **Telegram ID:** `{me.id}`
║ 🔹 **Username:** @{me.username or 'yoq'}
║ 🔸 **Ism:** {me.first_name or ''}
║ 🔹 **Familiya:** {me.last_name or ''}
║ 🔸 **Telefon:** {me.phone or 'Noma\'lum'}
║ 🔹 **Premium:** {premium}
║ 🔸 **Bot:** {bot}
║ 🔹 **Fotosurat:** {photo_info}
║ 🔸 **Dastur versiyasi:** v1.0
║ 🔹 **Sana:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
║ 🔸 **Status:** {join_date}
╚════════════════════════╝

📊 **Statistika:**
• Akkaunt yaratilgan: {join_date}
• Tizim vaqti: {int(time.time())}
• Userbot: Hullas v1.0
            """
            
            # Design uchun
            await message.edit(result, parse_mode='markdown')
            
        except Exception as e:
            await message.edit(f"❌ Xatolik: {str(e)}")