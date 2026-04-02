__version__ = (1, 1, 1, 1)

import asyncio
import base64
import io
import logging
import requests
import telethon
from time import gmtime
from typing import List, Optional, Tuple, Union
from PIL import Image, ImageDraw
from telethon.tl import types
from telethon.tl.patched import Message

logger = logging.getLogger(__name__)

class QuoteUtils:
    @staticmethod
    def parse_entities(entities: types.TypeMessageEntity) -> List[dict]:
        """Telethon entitylarni JSON formatga o'tkazish"""
        result = []
        if not entities:
            return result
        
        for entity in entities:
            try:
                entity_dict = entity.to_dict()
                entity_type = entity_dict.pop("_", "").replace("MessageEntity", "").lower()
                
                if not entity_type:
                    continue
                
                type_map = {
                    "bold": "bold",
                    "italic": "italic", 
                    "underline": "underline",
                    "strikethrough": "strikethrough",
                    "code": "code",
                    "pre": "pre",
                    "texturl": "text_link",
                    "url": "url",
                    "email": "email",
                    "phone": "phone_number",
                    "mention": "mention",
                    "mentionname": "text_mention",
                    "hashtag": "hashtag",
                    "cashtag": "cashtag",
                    "botcommand": "bot_command",
                    "spoiler": "spoiler",
                    "customemoji": "custom_emoji"
                }
                
                mapped_type = type_map.get(entity_type, entity_type)
                item = {
                    "type": mapped_type,
                    "offset": entity_dict.get("offset", 0),
                    "length": entity_dict.get("length", 0)
                }
                
                if entity_type == "texturl":
                    item["url"] = entity_dict.get("url", "")
                elif entity_type == "mentionname":
                    item["user"] = {"id": entity_dict.get("user_id", 0)}
                elif entity_type == "customemoji":
                    item["custom_emoji_id"] = str(entity_dict.get("document_id", ""))
                elif entity_type == "pre":
                    item["language"] = entity_dict.get("language", "")
                
                result.append(item)
            except Exception:
                continue
        
        return result

    @staticmethod
    def format_duration(seconds: Union[int, float]) -> str:
        """Soniyani MM:SS formatga o'tkazish"""
        time_struct = gmtime(seconds)
        if time_struct.tm_hour > 0:
            return f"{time_struct.tm_hour:02d}:{time_struct.tm_min:02d}:{time_struct.tm_sec:02d}"
        return f"{time_struct.tm_min:02d}:{time_struct.tm_sec:02d}"

    @staticmethod
    def get_media_description(message: Message, reply_context: bool = False) -> str:
        """Media fayllar uchun tavsif"""
        if message.photo and reply_context:
            return "📷 Фото"
        elif message.sticker and reply_context:
            emoji = message.file.emoji if hasattr(message.file, 'emoji') else "🗿"
            return f"{emoji} Стикер"
        elif message.video_note and reply_context:
            return "📹 Видеосообщение"
        elif message.video and reply_context:
            return "📹 Видео"
        elif message.gif:
            return "🖼 GIF"
        elif message.poll:
            return "📊 Опрос"
        elif message.geo:
            return "📍 Местоположение"
        elif message.contact:
            return "👤 Контакт"
        elif message.voice:
            duration = message.voice.attributes[0].duration if hasattr(message.voice, 'attributes') and message.voice.attributes else 0
            return f"🎵 Голосовое сообщение: {QuoteUtils.format_duration(duration)}"
        elif message.audio:
            duration = message.audio.attributes[0].duration if hasattr(message.audio, 'attributes') and message.audio.attributes else 0
            performer = message.audio.attributes[0].performer if hasattr(message.audio.attributes[0], 'performer') else ""
            title = message.audio.attributes[0].title if hasattr(message.audio.attributes[0], 'title') else ""
            return f"🎧 Музыка: {QuoteUtils.format_duration(duration)} | {performer} - {title}"
        elif isinstance(message.media, types.MessageMediaDocument) and not QuoteUtils.has_preview(message):
            return f"💾 Файл: {message.file.name}" if hasattr(message.file, 'name') else "💾 Файл"
        elif isinstance(message.media, types.MessageMediaDice):
            return f"{message.media.emoticon} Кость: {message.media.value}"
        elif isinstance(message, types.MessageService):
            return f"Сервисное сообщение: {message.action.to_dict().get('_')}"
        
        return ""

    @staticmethod
    def split_name(full_name: Optional[str]) -> Tuple[str, str]:
        """Ism va familiyani ajratish"""
        if not full_name:
            return "", ""
        
        parts = full_name.split()
        if len(parts) == 0:
            return "", ""
        elif len(parts) == 1:
            return parts[0], ""
        else:
            return parts[0], " ".join(parts[1:])

    @staticmethod
    def has_preview(message: Message) -> bool:
        """Media preview borligini tekshirish"""
        if message and message.media:
            return bool(
                message.photo or 
                message.sticker or 
                message.video or 
                message.video_note or 
                message.gif or 
                message.web_preview
            )
        return False

    @staticmethod
    def decode_waveform(waveform_bytes: Optional[bytes]) -> List[int]:
        """Voice waveform dekodlash"""
        if not waveform_bytes:
            return []
        
        bits_count = (len(waveform_bytes) * 8) // 5
        if bits_count <= 0:
            return []
        
        result = []
        last_index = bits_count - 1
        
        for i in range(last_index):
            bit_index = i * 5
            byte_index = bit_index // 8
            shift = bit_index % 8
            
            if byte_index + 1 < len(waveform_bytes):
                value = int.from_bytes(waveform_bytes[byte_index:byte_index + 2], "little")
            else:
                value = waveform_bytes[byte_index]
            
            result.append((value >> shift) & 0b11111)
        
        # Oxirgi element
        bit_index = last_index * 5
        byte_index = bit_index // 8
        shift = bit_index % 8
        
        if byte_index + 1 < len(waveform_bytes):
            value = int.from_bytes(waveform_bytes[byte_index:byte_index + 2], "little")
        else:
            value = waveform_bytes[byte_index]
        
        result.append((value >> shift) & 0b11111)
        
        return result

    @staticmethod
    async def process_image(image_bytes: bytes, circular: bool = False) -> Optional[str]:
        """Rasmni base64 formatga o'tkazish"""
        try:
            image = Image.open(io.BytesIO(image_bytes))
            if image.mode != "RGBA":
                image = image.convert("RGBA")
            
            if circular:
                size = min(image.size)
                mask = Image.new("L", (size, size), 0)
                draw = ImageDraw.Draw(mask)
                draw.ellipse((0, 0, size, size), fill=255)
                
                square = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                offset = ((size - image.width) // 2, (size - image.height) // 2)
                square.paste(image, offset)
                image = Image.composite(square, Image.new("RGBA", (size, size), (0, 0, 0, 0)), mask)
            
            output = io.BytesIO()
            image.save(output, format="PNG")
            return f"data:image/png;base64,{base64.b64encode(output.getvalue()).decode()}"
        except Exception as e:
            logger.error(f"Rasmni process qilishda xatolik: {e}")
            return None

    @staticmethod
    async def process_sticker(sticker_bytes: bytes) -> Optional[str]:
        """Stickerni base64 formatga o'tkazish"""
        try:
            image = Image.open(io.BytesIO(sticker_bytes))
            if image.mode not in ("RGBA", "LA"):
                image = image.convert("RGBA")
            elif image.mode == "LA":
                image = image.convert("RGBA")
            
            output = io.BytesIO()
            image.save(output, format="PNG")
            return f"data:image/png;base64,{base64.b64encode(output.getvalue()).decode()}"
        except Exception as e:
            logger.error(f"Stickerni process qilishda xatolik: {e}")
            return None

    @staticmethod
    async def get_media_data(client, media_obj, message: Message) -> Optional[dict]:
        """Media ma'lumotlarini olish"""
        try:
            if message.voice:
                for attr in message.voice.attributes or []:
                    if getattr(attr, "voice", False) and hasattr(attr, "waveform"):
                        return {"voice": {"waveform": QuoteUtils.decode_waveform(attr.waveform)}}
            
            file_bytes = await client.download_media(media_obj, bytes, thumb=-1)
            if not file_bytes:
                return None
            
            if message.sticker:
                sticker_data = await QuoteUtils.process_sticker(file_bytes)
                return {"url": sticker_data} if sticker_data else None
            
            image_data = await QuoteUtils.process_image(file_bytes, circular=bool(message.video_note))
            return {"url": image_data} if image_data else None
            
        except Exception as e:
            logger.error(f"Media ma'lumotlarini olishda xatolik: {e}")
            return None

    @staticmethod
    async def get_avatar(client, user_id: int) -> Optional[str]:
        """Foydalanuvchi avatarini olish"""
        try:
            avatar_bytes = await client.download_profile_photo(user_id, bytes)
            if avatar_bytes:
                return f"data:image/jpeg;base64,{base64.b64encode(avatar_bytes).decode()}"
        except Exception as e:
            logger.error(f"Avatar olishda xatolik: {e}")
        return None

    @staticmethod
    async def send_to_api(url: str, data: dict):
        """API ga so'rov yuborish"""
        try:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, lambda: requests.post(url, json=data, timeout=30))
        except Exception as e:
            logger.error(f"API so'rovida xatolik: {e}")
            return None

class YGQuotes:
    """YG Quotes moduli"""
    
    strings = {
        "name": "yg_quotes",
        "no_reply": "🙂 Нет реплая на сообщение",
        "processing": "🙂 Обработка…",
        "api_processing": "🙂 Ожидание ответа API…",
        "api_error": "🙂 Ошибка API: {}",
        "loading_media": "🙂 Отправка…",
        "no_args_or_reply": "🙂 Нет аргументов или реплая",
        "args_error": "🙂 Ошибка разбора аргументов. Запрос: {}",
        "too_many_messages": "🙂 Слишком много сообщений. Максимум: {}"
    }
    
    def __init__(self):
        self.client = None
        self.config = {
            "type": "quote",
            "bg_color": "#162330",
            "width": 512,
            "height": 768,
            "scale": 2,
            "emoji_brand": "apple",
            "max_messages": 15,
            "endpoint": "https://kok.gay/gayotes/generate"
        }
    
    async def client_ready(self, client, db):
        """Client tayyor bo'lganda"""
        self.client = client
    
    async def qcmd(self, message: Message):
        """
        .q - Oddiy qutatsiya
        Usage: .q [son] [fon_rangi] [!file]
        """
        try:
            args = message.text.split()[1:] if message.text else []
            reply = await message.get_reply_message()
            
            if not reply:
                await message.edit(self.strings["no_reply"])
                return
            
            status = await message.edit(self.strings["processing"])
            
            # Argumentlarni tahlil qilish
            as_file = "!file" in args
            count = 1
            bg_color = self.config["bg_color"]
            
            for arg in args:
                if arg == "!file":
                    continue
                elif arg.isdigit() and int(arg) > 0:
                    count = int(arg)
                else:
                    bg_color = arg
            
            if count > self.config["max_messages"]:
                await status.edit(self.strings["too_many_messages"].format(self.config["max_messages"]))
                return
            
            # Xabarlarni olish va tayyorlash
            messages_data = await self._collect_messages(message, count)
            if not messages_data:
                await status.edit(self.strings["api_error"].format("Xabarlarni to'plab bo'lmadi"))
                return
            
            # API ga yuborish uchun tayyorlash
            payload = {
                "backgroundColor": bg_color,
                "width": self.config["width"],
                "height": self.config["height"],
                "scale": self.config["scale"],
                "emojiBrand": self.config["emoji_brand"],
                "messages": messages_data,
                "format": "png" if as_file else "webp",
                "type": self.config["type"]
            }
            
            await status.edit(self.strings["api_processing"])
            response = await QuoteUtils.send_to_api(f"{self.config['endpoint']}.webp", payload)
            
            if not response or response.status_code != 200:
                error_msg = "Неизвестная ошибка"
                if response:
                    try:
                        error_data = response.json()
                        error_msg = error_data.get("error", f"HTTP {response.status_code}")
                    except:
                        error_msg = f"HTTP {response.status_code}"
                await status.edit(self.strings["api_error"].format(error_msg))
                return
            
            # Natijani yuborish
            file_buffer = io.BytesIO(response.content)
            file_buffer.name = f"YGQuote_{int(asyncio.get_event_loop().time())}.{'png' if as_file else 'webp'}"
            
            await self.client.send_file(
                message.chat_id,
                file_buffer,
                caption="",
                reply_to=message.id if message.is_reply else None,
                force_document=as_file
            )
            await status.delete()
            
        except Exception as e:
            await message.edit(f"❌ Xatolik: {str(e)}")
    
    async def fqcmd(self, message: Message):
        """
        .fq - Fake qutatsiya
        Usage: .fq @username text
        """
        try:
            raw_text = " ".join(message.text.split()[1:]) if message.text else ""
            reply = await message.get_reply_message()
            
            if not raw_text and not reply:
                await message.edit(self.strings["no_args_or_reply"])
                return
            
            status = await message.edit(self.strings["processing"])
            
            # Fake xabarlarni tayyorlash
            try:
                messages_data = await self._create_fake_messages(raw_text, reply)
            except (IndexError, ValueError) as e:
                await status.edit(self.strings["args_error"].format(message.text))
                return
            
            if len(messages_data) > self.config["max_messages"]:
                await status.edit(self.strings["too_many_messages"].format(self.config["max_messages"]))
                return
            
            # API ga yuborish
            payload = {
                "backgroundColor": self.config["bg_color"],
                "width": self.config["width"],
                "height": self.config["height"],
                "scale": self.config["scale"],
                "emojiBrand": self.config["emoji_brand"],
                "messages": messages_data,
                "format": "webp",
                "type": self.config["type"]
            }
            
            await status.edit(self.strings["api_processing"])
            response = await QuoteUtils.send_to_api(f"{self.config['endpoint']}.webp", payload)
            
            if not response or response.status_code != 200:
                error_msg = "Неизвестная ошибка"
                if response:
                    try:
                        error_data = response.json()
                        error_msg = error_data.get("error", f"HTTP {response.status_code}")
                    except:
                        error_msg = f"HTTP {response.status_code}"
                await status.edit(self.strings["api_error"].format(error_msg))
                return
            
            # Natijani yuborish
            file_buffer = io.BytesIO(response.content)
            file_buffer.name = f"YGFakeQuote_{int(asyncio.get_event_loop().time())}.webp"
            
            await self.client.send_file(
                message.chat_id,
                file_buffer,
                caption="",
                reply_to=message.id if message.is_reply else None
            )
            await status.delete()
            
        except Exception as e:
            await message.edit(f"❌ Xatolik: {str(e)}")
    
    async def _collect_messages(self, trigger_message: Message, count: int) -> Optional[List[dict]]:
        """Xabarlarni to'plash"""
        try:
            reply = await trigger_message.get_reply_message()
            messages = []
            
            async for msg in self.client.iter_messages(
                trigger_message.chat_id,
                limit=count,
                reverse=True,
                add_offset=1,
                offset_id=reply.id if reply else None
            ):
                messages.append(msg)
            
            result = []
            for msg in messages:
                try:
                    user_info = await self._get_user_info(msg)
                    if not user_info:
                        continue
                    
                    display_name = telethon.utils.get_display_name(user_info)
                    first_name, last_name = QuoteUtils.split_name(display_name)
                    avatar = await QuoteUtils.get_avatar(self.client, getattr(user_info, "id", 0)) if getattr(user_info, "id", None) else None
                    
                    # Reply xabar ma'lumotlari
                    reply_data = None
                    try:
                        reply_msg = await msg.get_reply_message()
                        if reply_msg:
                            reply_name = telethon.utils.get_display_name(reply_msg.sender)
                            reply_text = QuoteUtils.get_media_description(reply_msg, True)
                            if reply_msg.raw_text:
                                reply_text = f"{reply_text}. {reply_msg.raw_text}" if reply_text else reply_msg.raw_text
                            
                            reply_data = {
                                "name": reply_name,
                                "text": reply_text or "",
                                "entities": QuoteUtils.parse_entities(reply_msg.entities),
                                "chatId": reply_msg.sender.id if reply_msg.sender else msg.chat_id,
                                "from": {"name": reply_name}
                            }
                    except Exception:
                        reply_data = None
                    
                    # Media ma'lumotlari
                    media_data = None
                    media_obj = QuoteUtils.has_preview(msg)
                    if media_obj:
                        media_data = await QuoteUtils.get_media_data(self.client, media_obj, msg)
                    
                    # Matn va tavsif
                    text = msg.raw_text or ""
                    description = QuoteUtils.get_media_description(msg)
                    if description:
                        text = f"{text}\n\n{description}" if text else description
                    
                    # Xabar obyekti
                    message_obj = {
                        "from": {
                            "id": getattr(user_info, "id", 0),
                            "first_name": getattr(user_info, "first_name", "") or first_name,
                            "last_name": getattr(user_info, "last_name", "") or last_name,
                            "username": getattr(user_info, "username", None),
                            "name": display_name,
                            "photo": {"url": avatar} if avatar else {}
                        },
                        "text": text,
                        "entities": QuoteUtils.parse_entities(msg.entities),
                        "avatar": True
                    }
                    
                    # Voice waveform
                    if msg.voice:
                        for attr in msg.voice.attributes or []:
                            if getattr(attr, "voice", False) and hasattr(attr, "waveform"):
                                message_obj["voice"] = {"waveform": QuoteUtils.decode_waveform(attr.waveform)}
                    
                    # Media qo'shish
                    if media_data:
                        if "voice" in media_data:
                            message_obj["voice"] = media_data["voice"]
                        else:
                            message_obj["media"] = media_data
                    
                    # Emoji status
                    emoji_status = getattr(user_info, "emoji_status", None)
                    if getattr(emoji_status, "document_id", None):
                        message_obj["from"]["emoji_status"] = str(emoji_status.document_id)
                    
                    # Reply qo'shish
                    if reply_data:
                        message_obj["replyMessage"] = reply_data
                    
                    result.append(message_obj)
                except Exception:
                    continue
            
            return result if result else None
            
        except Exception as e:
            logger.error(f"Xabarlarni to'plashda xatolik: {e}")
            return None
    
    async def _get_user_info(self, message: Message):
        """Foydalanuvchi ma'lumotlarini olish"""
        try:
            if message.fwd_from:
                if message.fwd_from.from_id:
                    peer_id = message.fwd_from.from_id
                    user_id = peer_id.channel_id if isinstance(peer_id, types.PeerChannel) else peer_id.user_id
                    try:
                        return await self.client.get_entity(user_id)
                    except Exception:
                        return message.sender
                elif message.fwd_from.from_name:
                    return types.User(
                        id=hash(message.fwd_from.from_name) % 2147483647,
                        first_name=message.fwd_from.from_name,
                        username=None,
                        phone=None,
                        bot=False,
                        verified=False,
                        restricted=False,
                        scam=False,
                        fake=False,
                        premium=False
                    )
            return message.sender
        except Exception:
            return message.sender
    
    async def _create_fake_messages(self, args: str, reply: Optional[Message]) -> List[dict]:
        """Fake xabarlar yaratish"""
        async def parse_user(text_chunk: str):
            parts = text_chunk.split()
            if not parts:
                return None, ""
            
            identifier = parts[0]
            text = text_chunk.split(maxsplit=1)[1] if len(parts) > 1 else ""
            
            try:
                user = await self.client.get_entity(
                    int(identifier) if identifier.isdigit() else identifier
                )
                return user, text
            except Exception:
                return None, text
        
        # Agar faqat reply bo'lsa
        if reply and not args:
            user = reply.sender
            display_name = telethon.utils.get_display_name(user)
            first_name, last_name = QuoteUtils.split_name(display_name)
            avatar = await QuoteUtils.get_avatar(self.client, user.id) if getattr(user, "id", None) else None
            
            message_obj = {
                "from": {
                    "id": user.id,
                    "first_name": getattr(user, "first_name", "") or first_name,
                    "last_name": getattr(user, "last_name", "") or last_name,
                    "username": getattr(user, "username", None),
                    "name": display_name,
                    "photo": {"url": avatar} if avatar else {}
                },
                "text": "",
                "entities": [],
                "avatar": True
            }
            
            emoji_status = getattr(user, "emoji_status", None)
            if getattr(emoji_status, "document_id", None):
                message_obj["from"]["emoji_status"] = str(emoji_status.document_id)
            
            return [message_obj]
        
        # Agar reply va argumentlar bo'lsa
        if reply and args:
            user = reply.sender
            return await self._create_fake_messages(f"{getattr(user, 'id', '')} {args}", None)
        
        # Bir nechta fake xabarlar
        result = []
        for part in args.split("; "):
            try:
                reply_data = None
                
                if " -r " in part:
                    main_part, reply_part = part.split(" -r ", 1)
                    user1, text1 = await parse_user(main_part)
                    user2, text2 = await parse_user(reply_part)
                else:
                    user1, text1 = await parse_user(part)
                    user2, text2 = None, None
                
                if not user1:
                    continue
                
                display_name1 = telethon.utils.get_display_name(user1)
                first_name1, last_name1 = QuoteUtils.split_name(display_name1)
                avatar1 = await QuoteUtils.get_avatar(self.client, user1.id)
                
                if user2:
                    display_name2 = telethon.utils.get_display_name(user2)
                    avatar2 = await QuoteUtils.get_avatar(self.client, user2.id)
                    reply_data = {
                        "name": display_name2,
                        "text": text2,
                        "entities": [],
                        "chatId": user2.id,
                        "from": {
                            "name": display_name2,
                            "photo": {"url": avatar2} if avatar2 else {}
                        }
                    }
                
                message_obj = {
                    "from": {
                        "id": user1.id,
                        "first_name": getattr(user1, "first_name", "") or first_name1,
                        "last_name": getattr(user1, "last_name", "") or last_name1,
                        "username": getattr(user1, "username", None),
                        "name": display_name1,
                        "photo": {"url": avatar1} if avatar1 else {}
                    },
                    "text": text1,
                    "entities": [],
                    "avatar": True
                }
                
                emoji_status = getattr(user1, "emoji_status", None)
                if getattr(emoji_status, "document_id", None):
                    message_obj["from"]["emoji_status"] = str(emoji_status.document_id)
                
                if reply_data:
                    message_obj["replyMessage"] = reply_data
                
                result.append(message_obj)
            except Exception:
                continue
        
        return result

# Modulni yuklash uchun
async def setup(client):
    module = YGQuotes()
    await module.client_ready(client, None)
    return module