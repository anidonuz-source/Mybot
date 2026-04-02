import asyncio
import re
import os
import time
import ssl
import zipfile
from pathlib import Path
from urllib.parse import urlparse, urljoin
from itertools import cycle
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from telethon import events
from telethon.tl.patched import Message

class FrontGrabber:
    """Sayt frontendini zip analizator orqali yuklab oladi"""
    
    strings = {"name": "frontgrabber"}
    
    def __init__(self):
        self.client = None
        self.executor = ThreadPoolExecutor(max_workers=15)
    
    async def client_ready(self, client, db):
        self.client = client
    
    async def frontcmd(self, message: Message):
        """Sayt frontendini zip qiladi | .front <url> [limit]"""
        try:
            args = message.text.split()[1:]
            if not args:
                await message.edit("❌ URL kiriting: .front https://site.com 100")
                return
            
            url = args[0]
            max_pages = int(args[1]) if len(args) > 1 and args[1].isdigit() else 50
            
            # URL ni tekshirish
            parsed = urlparse(url if "://" in url else "http://" + url)
            if not parsed.netloc:
                await message.edit("❌ Noto'g'ri URL")
                return
            
            domain = parsed.netloc
            base_url = f"{parsed.scheme}://{parsed.netloc}"
            
            # Papka va fayl nomlari
            folder_name = f"dump_{domain}"
            zip_name = f"{domain}.zip"
            
            # Boshlash
            await message.edit(f"🌐 Sayt yuklanmoqda: {domain}\n📊 Limit: {max_pages} sahifa")
            
            # Papkani tozalash
            self._clean_folder(folder_name)
            
            # Yuklash jarayoni
            visited = set()
            to_visit = [base_url]
            downloaded_files = set()
            
            progress_emojis = cycle(["⏳", "⌛", "⏰"])
            page_count = 0
            
            while to_visit and page_count < max_pages:
                current_url = to_visit.pop(0)
                
                if current_url in visited:
                    continue
                
                visited.add(current_url)
                page_count += 1
                
                # HTML yuklash
                html, final_url = await self._download_html(current_url)
                if not html:
                    continue
                
                # HTML ni saqlash
                page_name = self._generate_page_name(final_url, page_count)
                page_path = os.path.join(folder_name, page_name)
                self._save_file(page_path, html)
                
                # Resurslarni ajratish
                resources = self._extract_resources(html)
                for resource in resources:
                    if resource not in downloaded_files:
                        downloaded_files.add(resource)
                        asyncio.create_task(
                            self._download_resource(resource, final_url, folder_name)
                        )
                
                # Yangi linklarni qo'shish
                new_links = self._extract_links(html)
                for link in new_links:
                    full_link = urljoin(final_url, link)
                    link_parsed = urlparse(full_link)
                    
                    # Faqat bir domenga
                    if link_parsed.netloc == parsed.netloc:
                        if full_link not in visited and full_link not in to_visit:
                            if page_count + len(to_visit) < max_pages:
                                to_visit.append(full_link)
                
                # Progress yangilash
                if page_count % 5 == 0 or page_count == 1:
                    emoji = next(progress_emojis)
                    progress = self._create_progress(page_count, max_pages)
                    
                    await message.edit(
                        f"{emoji} Yuklanmoqda...\n"
                        f"📄 Sahifalar: {page_count}/{max_pages}\n"
                        f"{progress}\n"
                        f"📂 Fayllar: {len(downloaded_files)}"
                    )
                
                await asyncio.sleep(0.3)
            
            # ZIP yaratish
            await self._create_zip(folder_name, zip_name)
            
            # Faylni yuborish
            with open(zip_name, 'rb') as f:
                await self.client.send_file(
                    message.chat_id,
                    f,
                    caption=f"✅ {domain} sayti yuklandi!\n📦 {zip_name}"
                )
            
            # Tozalash
            self._clean_folder(folder_name)
            if os.path.exists(zip_name):
                os.remove(zip_name)
            
            await message.delete()
            
        except Exception as e:
            await message.edit(f"❌ Xatolik: {str(e)}")
    
    # ================= YORDAMCHI FUNKSIYALAR =================
    
    async def _download_html(self, url):
        """HTML yuklash"""
        try:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(
                self.executor,
                lambda: self._sync_download_html(url)
            )
        except Exception:
            return None, None
    
    def _sync_download_html(self, url):
        """Threadda HTML yuklash"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            }
            
            req = urllib.request.Request(url, headers=headers)
            
            # SSL ni o'chirish
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            
            with urllib.request.urlopen(req, context=ctx, timeout=10) as response:
                if response.status == 200:
                    data = response.read()
                    
                    # Kodlashni aniqlash
                    try:
                        html = data.decode('utf-8')
                    except:
                        try:
                            html = data.decode('latin-1')
                        except:
                            html = data.decode('utf-8', errors='ignore')
                    
                    return html, response.url
            
            return None, None
            
        except Exception:
            return None, None
    
    async def _download_resource(self, resource_url, base_url, folder):
        """Resurs fayllarni yuklash"""
        try:
            full_url = urljoin(base_url, resource_url)
            
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.executor,
                lambda: self._sync_download_resource(full_url, folder)
            )
        except Exception:
            pass
    
    def _sync_download_resource(self, url, folder):
        """Threadda resurs yuklash"""
        try:
            # Fayl nomi
            file_name = self._get_filename(url)
            if not file_name:
                return
            
            # Papka turi
            folder_type = self._get_folder_type(file_name)
            
            # To'liq yo'l
            full_path = self._get_unique_path(folder, folder_type, file_name)
            
            # Yuklash
            headers = {'User-Agent': 'Mozilla/5.0'}
            req = urllib.request.Request(url, headers=headers)
            
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            
            with urllib.request.urlopen(req, context=ctx, timeout=5) as response:
                if response.status == 200:
                    data = response.read()
                    with open(full_path, 'wb') as f:
                        f.write(data)
                        
        except Exception:
            pass
    
    def _save_file(self, path, content):
        """Faylga yozish"""
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
        except Exception:
            pass
    
    async def _create_zip(self, folder, zip_name):
        """ZIP arxiv yaratish"""
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.executor,
                lambda: self._sync_create_zip(folder, zip_name)
            )
        except Exception:
            pass
    
    def _sync_create_zip(self, folder, zip_name):
        """Threadda ZIP yaratish"""
        try:
            with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zf:
                for root, dirs, files in os.walk(folder):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, folder)
                        zf.write(file_path, arcname)
        except Exception:
            pass
    
    def _clean_folder(self, folder):
        """Papkani tozalash"""
        if os.path.exists(folder):
            for root, dirs, files in os.walk(folder, topdown=False):
                for file in files:
                    os.remove(os.path.join(root, file))
                for dir in dirs:
                    os.rmdir(os.path.join(root, dir))
            try:
                os.rmdir(folder)
            except:
                pass
    
    def _generate_page_name(self, url, count):
        """Sahifa nomini yaratish"""
        parsed = urlparse(url)
        path = parsed.path
        
        if not path or path == '/':
            return 'index.html'
        
        name = Path(path).name
        if '.' not in name:
            return f'page_{count}.html'
        
        base, ext = os.path.splitext(name)
        return f'{base}.html'
    
    def _extract_resources(self, html):
        """HTML dan resurslarni ajratish"""
        patterns = [
            r'src="([^"]+)"',
            r'href="([^"]+)"',
            r"src='([^']+)'",
            r"href='([^']+)'",
            r'url\(["\']?([^"\'\)]+)["\']?\)'
        ]
        
        resources = []
        for pattern in patterns:
            matches = re.findall(pattern, html, re.IGNORECASE)
            for match in matches:
                if match and not match.startswith(('javascript:', '#', 'mailto:', 'data:')):
                    resources.append(match)
        
        return list(set(resources))
    
    def _extract_links(self, html):
        """HTML dan havolalarni ajratish"""
        links = re.findall(r'href="([^"]+)"', html, re.IGNORECASE)
        return [link for link in links if link and not link.startswith(('#', 'javascript:'))]
    
    def _get_filename(self, url):
        """URL dan fayl nomini olish"""
        try:
            path = urlparse(url).path
            name = Path(path).name.split('?')[0]
            if name:
                # Maxsus belgilarni olib tashlash
                name = re.sub(r'[<>:"/\\|?*]', '_', name)
                return name
        except Exception:
            pass
        return None
    
    def _get_folder_type(self, filename):
        """Fayl turi bo'yicha papka"""
        ext = filename.lower().split('.')[-1] if '.' in filename else ''
        
        if ext in ['css']:
            return 'css'
        elif ext in ['js']:
            return 'js'
        elif ext in ['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'ico']:
            return 'images'
        elif ext in ['woff', 'woff2', 'ttf', 'otf']:
            return 'fonts'
        else:
            return 'other'
    
    def _get_unique_path(self, base, subfolder, filename):
        """Benzersiz fayl yo'li"""
        folder = os.path.join(base, subfolder) if subfolder else base
        os.makedirs(folder, exist_ok=True)
        
        full_path = os.path.join(folder, filename)
        
        # Agar fayl mavjud bo'lsa, raqam qo'shamiz
        if not os.path.exists(full_path):
            return full_path
        
        name, ext = os.path.splitext(filename)
        counter = 1
        
        while True:
            new_name = f"{name}_{counter}{ext}"
            new_path = os.path.join(folder, new_name)
            if not os.path.exists(new_path):
                return new_path
            counter += 1
    
    def _create_progress(self, current, total, length=10):
        """Progress bari"""
        if total == 0:
            return '░' * length
        
        filled = int(length * current / total)
        return '█' * filled + '░' * (length - filled)

# Modulni yuklash uchun funktsiya
async def setup(client):
    module = FrontGrabber()
    await module.client_ready(client, None)
    return module