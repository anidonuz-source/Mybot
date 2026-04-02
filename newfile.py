import sys
import asyncio
import importlib.util
from pathlib import Path
from telethon import TelegramClient, events
from telethon.sessions import SQLiteSession
import logging
import yg_quotes
import tagall
import cleaner
import idinfo
import helper

logging.basicConfig(level=logging.WARNING)

# Konfiguratsiya
API_ID = 7993084
API_HASH = 'd4698adbada1e0f695ffeca6c0ab7c40'
SESSION_FILE = 'hullas.session'

client = TelegramClient(SESSION_FILE, API_ID, API_HASH)

class ModuleManager:
    def __init__(self):
        self.modules = {}
    
    async def load_module(self, module_name, file_path):
        try:
            spec = importlib.util.spec_from_file_location(module_name, file_path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            
            module_class = None
            for obj in module.__dict__.values():
                if isinstance(obj, type) and hasattr(obj, 'strings'):
                    if module_name in obj.strings.get('name', ''):
                        module_class = obj
                        break
            
            if module_class:
                module_instance = module_class()
                
                if hasattr(module_instance, 'client_ready'):
                    await module_instance.client_ready(client, None)
                
                self.modules[module_name] = module_instance
                
                await self.register_commands(module_instance, module_name)
                
                print(f"✅ {module_name} moduli yuklandi!")
                return True
            
            print(f"❌ {module_name} moduli klasini topib bo'lmadi")
            return False
            
        except Exception as e:
            print(f"❌ {module_name} modulini yuklashda xatolik: {e}")
            return False
    
    async def register_commands(self, module_instance, module_name):
        # TagAll
        if hasattr(module_instance, 'tagallcmd'):
            @client.on(events.NewMessage(pattern=r'\.tagall'))
            async def tagall_handler(event):
                await module_instance.tagallcmd(event)
        
        # Clear
        if hasattr(module_instance, 'clearcmd'):
            @client.on(events.NewMessage(pattern=r'\.clear'))
            async def clear_handler(event):
                await module_instance.clearcmd(event)
        
        # ConDel
        if hasattr(module_instance, 'condelcmd'):
            @client.on(events.NewMessage(pattern=r'\.condel'))
            async def condel_handler(event):
                await module_instance.condelcmd(event)
        
        # ID
        if hasattr(module_instance, 'idcmd'):
            @client.on(events.NewMessage(pattern=r'\.id'))
            async def id_handler(event):
                await module_instance.idcmd(event)
        
        # Help
        if hasattr(module_instance, 'helpcmd'):
            @client.on(events.NewMessage(pattern=r'\.help'))
            async def help_handler(event):
                await module_instance.helpcmd(event)
        
        # Ping
        if hasattr(module_instance, 'pingcmd'):
            @client.on(events.NewMessage(pattern=r'\.ping'))
            async def ping_handler(event):
                await module_instance.pingcmd(event)
        
        # YG Quotes
        if hasattr(module_instance, 'qcmd'):
            @client.on(events.NewMessage(pattern=r'\.q'))
            async def q_handler(event):
                await module_instance.qcmd(event)
        
        if hasattr(module_instance, 'fqcmd'):
            @client.on(events.NewMessage(pattern=r'\.fq'))
            async def fq_handler(event):
                await module_instance.fqcmd(event)

# Modullar ro'yxati
MODULES_TO_LOAD = [
    ('yg_quotes', 'yg_quotes.py'),
    ('tagall', 'tagall.py'),
    ('cleaner', 'cleaner.py'),
    ('idinfo', 'idinfo.py'),
    ('helper', 'helper.py'),
]

async def main():
    await client.start()
    print("""
╔══════════════════════════╗
║   🚀 HULLAS USERBOT     ║
║      Version 2.2        ║
╠══════════════════════════╣
║ 📦 Yuklanayotgan modullar║
╚══════════════════════════╝
    """)
    
    manager = ModuleManager()
    
    for module_name, file_path in MODULES_TO_LOAD:
        if Path(file_path).exists():
            await manager.load_module(module_name, file_path)
        else:
            print(f"⚠️ {file_path} fayli topilmadi")
    
    print("""
╔══════════════════════════╗
║   ✅ USERBOT FAOL       ║
╠══════════════════════════╣
║ 📋 Mavjud komandalar:   ║
║ • .help - Yordam        ║
║ • .ping - Tezlik test   ║
║ • .tagall - Guruh tag   ║
║ • .clear - Xabarlar     ║
║ • .condel - Kontaktlar  ║
║ • .id - Akkaunt info    ║
║ • .q - Quote            ║
║ • .fq - Fake quote      ║
╠══════════════════════════╣
║ 🤖 @Ybanbek uchun       ║
╚══════════════════════════╝
    """)
    
    # Start message yuborish
    try:
        me = await client.get_me()
        start_msg = f"""
🔔 **HULLAS USERBOT ISHGA TUSHDI**

👤 **Foydalanuvchi:** {me.first_name or ''} {me.last_name or ''}
🆔 **ID:** `{me.id}`
📅 **Sana:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
✅ **Status:** Faol

💬 **.help** komandasi bilan boshqaruv menyusini ko'ring
        """
        await client.send_message('me', start_msg, parse_mode='markdown')
    except:
        pass
    
    await client.run_until_disconnected()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Userbot to'xtatildi")
    except Exception as e:
        print(f"❌ Xatolik: {e}")