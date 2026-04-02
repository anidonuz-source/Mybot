import asyncio
from telethon import events, types

class TagAllModule:
    strings = {"name": "tagall"}
    
    def __init__(self):
        self.client = None
    
    async def client_ready(self, client, db):
        self.client = client
    
    async def tagallcmd(self, message):
        """Guruhdagi barcha a'zolarni tag qilish: .tagall [text]"""
        try:
            if not message.is_group:
                await message.edit("⚠️ Bu faqat guruhlarda ishlaydi")
                return
            
            args = message.text.split()
            tag_text = " ".join(args[1:]) if len(args) > 1 else ""
            
            await message.edit("👥 A'zolarni tag qilish...")
            
            participants = []
            async for user in self.client.iter_participants(message.chat_id):
                if not user.bot and not user.deleted:
                    participants.append(user)
            
            if not participants:
                await message.edit("❌ Tag qiladigan a'zo topilmadi")
                return
            
            # Tag qilish
            tags = []
            for user in participants[:50]:  # Bir vaqtda 50 tag
                if user.username:
                    tags.append(f"@{user.username}")
                else:
                    tags.append(f"[{user.first_name or ''} {user.last_name or ''}](tg://user?id={user.id})")
            
            result = f"🔔 **Guruh a'zolari:**\n\n" + "\n".join(tags)
            if tag_text:
                result = f"📢 **{tag_text}**\n\n" + result
            
            # Xabarni yuborish
            await message.delete()
            await self.client.send_message(message.chat_id, result, parse_mode='markdown')
            
        except Exception as e:
            await message.edit(f"❌ Xatolik: {str(e)}")