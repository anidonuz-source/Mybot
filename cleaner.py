import asyncio
from telethon import events, types

class CleanerModule:
    strings = {"name": "cleaner"}
    
    def __init__(self):
        self.client = None
        self.deleting = False
    
    async def client_ready(self, client, db):
        self.client = client
    
    async def clearcmd(self, message):
        """Chatdagi barcha xabarlarni o'chirish: .clear"""
        try:
            if not message.is_group and not message.is_private:
                await message.edit("⚠️ Bu faqat guruh va shaxsiy chatlarda ishlaydi")
                return
            
            await message.edit("🗑️ Xabarlar o'chirilmoqda...")
            
            count = 0
            async for msg in self.client.iter_messages(message.chat_id, from_user="me"):
                try:
                    await msg.delete()
                    count += 1
                    await asyncio.sleep(0)  # Rate limit uchun
                except:
                    continue
            
            await message.edit(f"✅ {count} ta xabar o'chirildi")
            await asyncio.sleep(2)
            await message.delete()
            
        except Exception as e:
            await message.edit(f"❌ Xatolik: {str(e)}")
    
    async def condelcmd(self, message):
        """Barcha kontaktlarni o'chirish: .condel"""
        try:
            await message.edit("📇 Kontaktlar o'chirilmoqda...")
            
            contacts = await self.client.get_contacts()
            count = 0
            
            for contact in contacts:
                try:
                    await self.client.delete_contacts(contact)
                    count += 1
                    await asyncio.sleep(1)  # Rate limit uchun
                except:
                    continue
            
            await message.edit(f"✅ {count} ta kontakt o'chirildi")
            
        except Exception as e:
            await message.edit(f"❌ Xatolik: {str(e)}")