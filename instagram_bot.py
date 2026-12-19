#!/usr/bin/env python3
"""
🔐 INSTAGRAM BOT - GROUP CHATS WITH AGENT API
Full-featured Instagram bot for group chats with same features as Telegram bot
Uses instagrapi with agent headers to avoid API blocking
"""

import os
import json
import logging
import time
import threading
from datetime import datetime
from instagrapi import Client
from instagrapi.exceptions import LoginRequired, PleaseWaitFewMinutes, TwoFactorRequired
import io

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

WATERMARK = "made by AMAN -IG-@they_knows_aman"
MONITORED_GROUPS_FILE = "monitored_groups.json"
ADMINS_FILE = "admin_ids.json"

# OWNER USERNAMES - Admin accounts who can use commands
OWNER_USERNAMES = ["@they_knows_aman"]

def load_admins():
    """Load admin usernames from file"""
    global OWNER_USERNAMES
    try:
        if os.path.exists(ADMINS_FILE):
            with open(ADMINS_FILE, 'r') as f:
                OWNER_USERNAMES = json.load(f)
            logger.info(f"✓ Loaded {len(OWNER_USERNAMES)} admins from file")
        else:
            save_admins()
    except Exception as e:
        logger.error(f"❌ Error loading admins: {str(e)}")

def save_admins():
    """Save admin usernames to file for persistence"""
    try:
        with open(ADMINS_FILE, 'w') as f:
            json.dump(OWNER_USERNAMES, f, indent=2)
        logger.info(f"✓ Saved {len(OWNER_USERNAMES)} admins to file")
    except Exception as e:
        logger.error(f"❌ Error saving admins: {str(e)}")

# Global state tracking - PER GROUP CHAT
group_modes = {}  # Per-group mode tracking
group_spam_active = {}  # Track spam per group
group_rename_active = {}  # Track bio change per group
group_pfp_active = {}  # Track PFP change per group
group_comment_active = {}  # Track comment spam per group
group_swipe_active = {}  # Track swipe mode per group
group_slidespam_active = {}  # Track slidespam per group
group_emoji_base = {}  # Store base text for emoji cycling
group_target_user_id = {}  # Store target user per group for slidespam/swipe
group_target_message = {}  # Store message per group for slidespam
custom_spam_text = {}  # Store custom spam text per group
control_lock = threading.Lock()

SPAM_MESSAGE_1 = "AMAN PAPA HI KHEDE ~ ❤️‍🔥💗"
SPAM_MESSAGE_2 = "AMAN DADDY ALWAYS ON TOP 💀⚡"
GC_RENAME_1 = "AMAN DADDY ON TOP ❤️‍🩹"
GC_RENAME_2 = "AMAN DADDY KA KABZA 😇🎀"
GC_RENAME_3 = "AMAN DADDY SUPREME 👑✨"

# Heart emojis for bio cycling
HEART_EMOJIS = [
    "❤️","🧡","💛","💚","💙","💜","🖤","🤍","🤎","🩷","🩶","🩵",
    "💔","💕","💞","💓","💗","💖","💘","💝","💀",
    "🌹","🔥","💋","✨","💫","🎀"
]

# RAID TEXTS - For swipe mode
RAID_TEXTS = [
    "Try ben ci भोसड़ी beta",
    "😂😂😂😂Try ma randy 😂😂😂😂",
    "Teri mom ko i love u ree😆💔🖕🏽",
    "Tmkc pe chppl hi chppl marunga !!🔥😂🩴",
    "😉😈🔥هههههههههههههه Teri maa रंडी",
    "𝐂ʜʟ 𝐇ᴀʀᴍᴢᴀᴅ𝐈 𝐊ᴇ लड़के 💛🤍🩵",
]

LOOP_DELAY = 0.11
global_speed = 0.11

# AGENT CONFIGURATION - Multi-threaded spam workers
MAX_AGENTS = 10  # Max number of parallel workers (agents)
AGENT_DELAY = 150  # Delay in ms between messages per agent
NUM_AGENTS = 3  # Default number of active agents (can be changed per group)

UNAUTHORIZED_MESSAGE = "CHAL BHIKARI TERI BAS KE COMNAND NHI HAI SAMJHA TMKC !💀❤️‍🩹"

# Track agents per group
group_agents_count = {}  # Number of agents per group
group_agent_delays = {}  # Delay per group
group_reply_to_message_id = {}  # Message ID to reply to for slidespam/swipe

# Image spam tracking
group_spamimg_active = {}  # Track image spam per group
group_target_image = {}  # Store target image for spam
group_speed_multiplier = {}  # Speed multiplier per group
group_swipe_target_name = {}  # Target name for swipe raids
bot_start_time = time.time()  # For ping calculation

# Global control settings
global_control_active = False  # Global control mode
global_control_gc = None  # The GC that has global control
combo_rename_text = {}  # Store rename text for combo (/setnc)
combo_spam_text = {}  # Store spam text for combo (/setsp)
combo_active = {}  # Track combo (spnc) per group

# Chat mode tracking
group_chat_active = {}  # Track if chat mode is on per group

# ================================================================
# INSTAGRAM ACCOUNT CREDENTIALS - Add up to 10 accounts
# PROXY SUPPORT: Set PROXY_URL env var if IP is blocked
# Example: PROXY_URL="http://username:password@proxy.com:8080"
# ================================================================
PROXY_URL = os.getenv("PROXY_URL", "")  # Optional proxy for IP rotation

ACCOUNTS = [
    {"username": "aman_papa_ka_gulaam", "password": "AMAN00786"},  # Bot 1 - Your main account
    {"username": "#username here", "password": "#password here"},  # Bot 2 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 3 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 4 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 5 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 6 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 7 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 8 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 9 - Add your account username and password
    {"username": "#username here", "password": "#password here"},  # Bot 10 - Add your account username and password
]

class InstagramBotGroup:
    def __init__(self, bot_num, username, password, active_bots_count, bot_index):
        self.bot_num = bot_num
        self.username = username
        self.password = password
        self.active_bots_count = active_bots_count
        self.bot_index = bot_index
        self.cl = None
        self.monitored_groups = {}
        self.running = True
        self.last_message_id = 0
        self.load_groups()
        self.login()
    
    def login(self):
        """Login to Instagram with session file, proxy, and 2FA support"""
        global OWNER_USERNAMES
        session_file = f"session_{self.username}.json"
        
        try:
            # Create client - instagrapi uses realistic device headers by default
            self.cl = Client()
            logger.info(f"🤖 Bot {self.bot_num}: 📱 Client created with default realistic device headers")
            
            # Apply proxy if configured
            if PROXY_URL:
                logger.info(f"🤖 Bot {self.bot_num}: 🌐 Using proxy to bypass IP block")
                try:
                    import requests
                    proxies = {"http": PROXY_URL, "https": PROXY_URL}
                    self.cl.proxy = PROXY_URL
                    logger.info(f"🤖 Bot {self.bot_num}: ✅ Proxy configured")
                except Exception as e:
                    logger.warning(f"🤖 Bot {self.bot_num}: ⚠️ Proxy setup issue: {e}")
            
            # Try to load saved session first
            if os.path.exists(session_file):
                try:
                    self.cl.load_settings(session_file)
                    logger.info(f"🤖 Bot {self.bot_num}: ✅ Loaded saved session for {self.username}")
                    clean_username = f"@{self.username}" if not self.username.startswith('@') else self.username
                    if clean_username.lower() not in [u.lower() for u in OWNER_USERNAMES]:
                        OWNER_USERNAMES.append(clean_username)
                        save_admins()
                    return True
                except Exception as e:
                    logger.info(f"🤖 Bot {self.bot_num}: Session load failed, trying fresh login: {e}")
            
            # Fresh login with 2FA support
            try:
                self.cl.login(self.username, self.password)
            except TwoFactorRequired:
                logger.warning(f"🤖 Bot {self.bot_num}: 🔐 2FA REQUIRED!")
                logger.warning(f"🤖 Bot {self.bot_num}: ⏳ Enter your 6-digit OTP code when prompted...")
                try:
                    verification_code = input(f"Enter 6-digit OTP for {self.username}: ")
                    logger.info(f"🤖 Bot {self.bot_num}: Submitting OTP code...")
                    self.cl.login(self.username, self.password, verification_code=verification_code)
                except Exception as e:
                    logger.error(f"🤖 Bot {self.bot_num}: ❌ 2FA login failed: {e}")
                    return False
            
            logger.info(f"🤖 Bot {self.bot_num}: ✅ Logged in as {self.username}")
            
            # Save session
            try:
                self.cl.dump_settings(session_file)
                logger.info(f"🤖 Bot {self.bot_num}: 💾 Session saved for {self.username}")
            except:
                pass
            
            # Auto-add logged-in account as admin
            clean_username = f"@{self.username}" if not self.username.startswith('@') else self.username
            if clean_username.lower() not in [u.lower() for u in OWNER_USERNAMES]:
                OWNER_USERNAMES.append(clean_username)
                save_admins()
                logger.info(f"🤖 Bot {self.bot_num}: ✨ Auto-added {clean_username} as admin")
            
            return True
        except (LoginRequired, PleaseWaitFewMinutes):
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Login failed - check credentials or IP is blocked")
            return False
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Login error: {e}")
            return False
    
    def load_groups(self):
        try:
            if os.path.exists(MONITORED_GROUPS_FILE):
                with open(MONITORED_GROUPS_FILE, 'r') as f:
                    self.monitored_groups = json.load(f)
                logger.info(f"🤖 Bot {self.bot_num}: ✓ Loaded {len(self.monitored_groups)} monitored groups")
            else:
                self.monitored_groups = {}
                self.save_groups()
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Error loading groups: {str(e)}")
            self.monitored_groups = {}
    
    def save_groups(self):
        try:
            with open(MONITORED_GROUPS_FILE, 'w') as f:
                json.dump(self.monitored_groups, f, indent=2)
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Error saving groups: {str(e)}")
    
    def add_group(self, group_id, group_name):
        self.monitored_groups[str(group_id)] = {
            'name': group_name,
            'added_at': str(datetime.now())
        }
        self.save_groups()
        logger.info(f"🤖 Bot {self.bot_num}: ✅ Added group {group_id}: {group_name}")
    
    def is_owner(self, username):
        """Check if user is authorized owner"""
        clean_username = username if username.startswith('@') else f"@{username}"
        return any(owner.lower() == clean_username.lower() for owner in OWNER_USERNAMES)
    
    def generate_hinglish_reply(self, user_text):
        """Generate Hinglish response with sigma personality"""
        import random
        
        user_text_lower = user_text.lower()
        
        # Hinglish responses with sigma energy
        hinglish_responses = [
            "Haha mazza aa gaya 😂💀",
            "Tune kya kaha bhai? Samjh nahi aaya 💀",
            "Sigma energy detect hua 🔥",
            "Tujhe to logic nahi samajh aata 😂",
            "Arre haan haan, bilkul baat hai 💯",
            "Bc itna mat soch, headache ho jayega 😂",
            "Tere hisaab se sab galat hu main 💀",
            "Samaj gaya main, pr tujhe samjhana mushkil hai 😂",
            "Chal chal, tera baap hoon na 💪",
            "Ye to typical move hai 😂🔥",
            "Sabko yahi problem hai 💯",
            "Acha beta, tujhe samajhane ki try kar dunga 😂",
            "Arre mera scene alag hi hai 🔥",
            "Tere jaisa sab nahi socha karta 💀",
            "Vibe check: failed 😂",
            "Cool ho gaya bc 💯",
            "Mujhe to sab samajh aa gaya 🧠",
            "Ye dekho, expert aag gaya 😂",
            "Bande ko ego ho gaya 💀",
            "Haan bhai, nahi nahi, tujhe hi sab pata hai 😂",
            "Main soch nahi sakta itna 💀",
            "Arre ye to different angle tha 🔥",
            "Tere hisaab se to main galat hi ek",
            "Chup kar, mujhe bata 😂",
            "Kaltak ye suna nahi tha 💯",
            "Samajhta nahi ye ladka 😂",
            "Bas bas, ab kaafi ho gaya 💀",
        ]
        
        # If message has bad words, match that energy
        bad_words = ['bhosdi', 'tmkc', 'randi', 'chut', 'madarchod', 'behenchod', 'gandu', 'chodu']
        has_bad = any(word in user_text_lower for word in bad_words)
        
        if has_bad:
            bad_word_replies = [
                "Abe tere se hi seekha hoon 😂💀",
                "Bc tujhe dekh kar to samajh aa gaya 💯",
                "Chal re gadha, tujhe kya pta 😂",
                "Ruk ruk, ye mujhe sikhay 💀",
                "Arre ye to standard move hai 😂🔥",
                "Tune ye dialogue kahan se liya? 💀",
                "Haan haan, sab nikal gaya 😂",
                "Bhai ye kaunsa dialogue hai 💯",
                "Mera to samne wala badnaam ho jayega 😂",
                "Beta ye sirf you jaanti ho 💀",
            ]
            return random.choice(bad_word_replies)
        
        return random.choice(hinglish_responses)
    
    def send_group_message(self, thread_id, text):
        """Send message to group chat"""
        try:
            if not self.cl:
                return False
            self.cl.direct_send(text, thread_ids=[thread_id])
            logger.info(f"🤖 Bot {self.bot_num}: 📢 Message sent to group {thread_id}")
            return True
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Send message error: {e}")
            return False
    
    def send_group_reply(self, thread_id, text, reply_to_message_id):
        """Send reply to specific message in group"""
        try:
            if not self.cl:
                return False
            self.cl.direct_send(text, thread_ids=[thread_id], reply_to_id=reply_to_message_id)
            logger.info(f"🤖 Bot {self.bot_num}: 💬 Reply sent to message {reply_to_message_id} in group {thread_id}")
            return True
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Send reply error: {e}")
            return False
    
    def rename_thread(self, thread_id, new_name):
        """Rename group/thread title using API"""
        try:
            if not self.cl:
                return False
            result = self.cl.private_request(
                f"direct_v2/threads/{thread_id}/update_title/",
                data={"title": new_name},
                with_signature=False
            )
            if result.get("status") == "ok":
                logger.info(f"🤖 Bot {self.bot_num}: ✅ Group renamed to: {new_name}")
                return True
            else:
                logger.error(f"🤖 Bot {self.bot_num}: ❌ Rename failed: {result}")
                return False
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Rename error: {e}")
            return False
    
    def update_bio(self, bio_text):
        """Update Instagram bio"""
        try:
            if not self.cl:
                return False
            self.cl.account_edit(biography=bio_text)
            logger.info(f"🤖 Bot {self.bot_num}: ✅ Bio updated: {bio_text}")
            return True
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Bio error: {e}")
            return False
    
    def cycle_bio_with_emojis(self, base_text):
        """Cycle through bio text with different emojis"""
        try:
            if not self.cl:
                return False
            for emoji in HEART_EMOJIS[:10]:
                new_bio = f"{base_text} {emoji}"
                self.update_bio(new_bio)
                time.sleep(global_speed)
            logger.info(f"🤖 Bot {self.bot_num}: ✨ Bio emoji cycle completed")
            return True
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Bio cycle error: {e}")
            return False
    
    def get_group_messages(self, thread_id, amount=10):
        """Get recent messages from group chat"""
        try:
            if not self.cl:
                return []
            messages = self.cl.direct_messages(thread_id, amount=amount)
            return messages
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Get messages error: {e}")
            return []
    
    def process_message(self, message, thread_id, sender_username):
        """Process incoming message and handle commands"""
        global group_modes, group_target_user_id, group_target_message, group_spam_active, group_slidespam_active, group_swipe_active, custom_spam_text, group_rename_active, group_emoji_base, OWNER_USERNAMES, group_reply_to_message_id, group_vn_language, group_spamimg_active, group_target_image, group_speed_multiplier, group_swipe_target_name, bot_start_time, global_control_active, global_control_gc, combo_rename_text, combo_spam_text, combo_active, group_chat_active
        
        try:
            text = getattr(message, 'text', '') or ''
            text = text.strip() if text else ''
            message_id = getattr(message, 'id', None)
            thread_id_str = str(thread_id)
            
            # CHECK IF CHAT MODE IS ACTIVE - if yes, respond to all messages
            if group_chat_active.get(thread_id_str, False):
                if text and not text.startswith('/chatoff'):
                    # Generate Hinglish response and reply to user
                    reply_text = self.generate_hinglish_reply(text)
                    if self.bot_num == 1:
                        self.send_group_reply(thread_id, f"@{sender_username}: {reply_text}", message_id)
                    return
                elif text and text.startswith('/chatoff'):
                    # Handle chatoff during chat mode
                    with control_lock:
                        group_chat_active[thread_id_str] = False
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "💬 CHAT MODE OFF - Commands enabled again!")
                    return
            
            # Capture reply-to message ID - Instagram API limitation: replies may not have metadata
            # Try to detect reply context through message attributes
            reply_to_id = None
            for attr in ['replied_to_message_id', 'reply_to_message_id', 'quote_id', 'replied_to', 'parent_id']:
                if hasattr(message, attr):
                    val = getattr(message, attr, None)
                    if val and not isinstance(val, bool):
                        reply_to_id = val if isinstance(val, (str, int)) else getattr(val, 'id', None)
                        if reply_to_id:
                            break
            
            # FALLBACK: If no reply detected, use previous message ID from group
            # This handles Instagram's API limitation where replies aren't explicitly tagged
            if text and text.startswith('/') and not reply_to_id:
                try:
                    # Get last message in group (excluding this one) to use as reply target
                    recent = self.get_group_messages(thread_id, amount=3)
                    if recent and len(recent) > 1:
                        # Find the message right before this command
                        for msg in recent[1:]:
                            prev_id = getattr(msg, 'id', None)
                            if prev_id and prev_id != message_id:
                                reply_to_id = prev_id
                                break
                except:
                    pass
            
            # Check for commands
            if text and text.startswith('/'):
                logger.info(f"🤖 Bot {self.bot_num}: 📨 COMMAND RECEIVED: '{text}' | USER: {sender_username} | OWNER CHECK: {self.is_owner(sender_username)}")
                
                if not self.is_owner(sender_username):
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, UNAUTHORIZED_MESSAGE)
                    logger.info(f"🤖 Bot {self.bot_num}: 🚫 Unauthorized command by {sender_username}")
                    return
                
                # SPAM COMMAND
                if text.strip().lower().startswith('/spam'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1 and parts[1].strip():
                        custom_text = parts[1].strip()
                        with control_lock:
                            custom_spam_text[thread_id_str] = custom_text
                            group_spam_active[thread_id_str] = True
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"𝐂𝐔𝐒𝐓𝐎𝐌 𝐒𝐏𝐀𝐌 𝐀𝐂𝐓𝐈𝐕𝐀𝐓𝐄𝐃\n𝐓𝐞𝐱𝐭: {custom_text}")
                    else:
                        with control_lock:
                            group_spam_active[thread_id_str] = True
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "𝐒𝐏𝐀𝐌 𝐌𝐎𝐃𝐄 𝐀𝐂𝐓𝐈𝐕𝐀𝐓𝐄𝐃")
                
                # RENAME/GROUP NAME CHANGE COMMAND
                elif text.strip().lower().startswith('/rename'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1:
                        new_name = parts[1].strip()
                        with control_lock:
                            group_emoji_base[thread_id_str] = new_name
                            group_rename_active[thread_id_str] = True
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"✨ GC NAME CYCLING: {new_name} (use /stoprename to stop)")
                        # Start rename loop in background
                        threading.Thread(
                            target=self.run_rename_loop,
                            args=(thread_id_str, thread_id),
                            daemon=True
                        ).start()
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "⚠️ Usage: /rename <new group name>")
                
                # SUDO COMMAND - GIVE ADMIN
                elif text.strip().lower().startswith('/sudo'):
                    parts = text.split(' ', 1)
                    target_username = None
                    
                    # Method 1: Direct username argument /sudo @username or /sudo username
                    if len(parts) > 1 and parts[1].strip():
                        target_username = parts[1].strip()
                    # Method 2: Reply to someone
                    elif reply_to_id:
                        try:
                            messages = self.get_group_messages(thread_id, amount=30)
                            for msg in messages:
                                if getattr(msg, 'id', None) == reply_to_id:
                                    if hasattr(msg, 'user') and hasattr(msg.user, 'username'):
                                        target_username = str(msg.user.username)
                                    break
                        except Exception as e:
                            logger.error(f"🤖 Bot {self.bot_num}: Sudo reply error: {e}")
                    
                    if target_username:
                        clean_target = f"@{target_username}" if not target_username.startswith('@') else target_username
                        if clean_target.lower() not in [u.lower() for u in OWNER_USERNAMES]:
                            with control_lock:
                                OWNER_USERNAMES.append(clean_target)
                                save_admins()
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"✅ {clean_target} is now ADMIN! 👑")
                        logger.info(f"🤖 Bot {self.bot_num}: 👑 {clean_target} promoted to admin")
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "⚠️ Usage: /sudo @username OR reply to someone + /sudo")
                
                # DELSUDO COMMAND - REMOVE ADMIN
                elif text.strip().lower().startswith('/delsudo'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1:
                        admin_name = parts[1].strip()
                        clean_admin = f"@{admin_name}" if not admin_name.startswith('@') else admin_name
                        if clean_admin.lower() in [u.lower() for u in OWNER_USERNAMES]:
                            with control_lock:
                                OWNER_USERNAMES = [u for u in OWNER_USERNAMES if u.lower() != clean_admin.lower()]
                                save_admins()
                            if self.bot_num == 1:
                                self.send_group_message(thread_id, f"❌ {clean_admin} is no longer ADMIN!")
                            logger.info(f"🤖 Bot {self.bot_num}: ❌ Removed {clean_admin} from admins")
                        else:
                            if self.bot_num == 1:
                                self.send_group_message(thread_id, f"⚠️ {clean_admin} is not an admin!")
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "⚠️ Usage: /delsudo <username>")
                
                # SLIDESPAM COMMAND
                elif text.strip().lower().startswith('/slidespam'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1:
                        target_msg = parts[1]
                        with control_lock:
                            group_target_message[thread_id_str] = target_msg
                            group_slidespam_active[thread_id_str] = True
                            if reply_to_id:
                                group_reply_to_message_id[thread_id_str] = reply_to_id
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"🎯 SLIDESPAM ACTIVATED! Replying with: '{target_msg}' 🚀")
                        # Start slidespam loop in background
                        threading.Thread(
                            target=self.run_slidespam_loop,
                            args=(thread_id_str, thread_id),
                            daemon=True
                        ).start()
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "⚠️ Usage: /slidespam <message> (use as reply)")
                
                # SLIDESTOP COMMAND
                elif text.strip().lower() == '/slidestop':
                    with control_lock:
                        group_slidespam_active[thread_id_str] = False
                        group_target_message[thread_id_str] = None
                        group_reply_to_message_id.pop(thread_id_str, None)
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🛑 SLIDESPAM STOPPED!")
                
                # SWIPE COMMAND
                elif text.strip().lower().startswith('/swipe'):
                    parts = text.split(' ', 1)
                    target_name = parts[1].strip() if len(parts) > 1 else "TARGET"
                    with control_lock:
                        group_swipe_target_name[thread_id_str] = target_name
                        group_swipe_active[thread_id_str] = True
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, f"⚡ SWIPE MODE ACTIVATED! Target: {target_name} 🔥")
                    # Start swipe loop in background
                    threading.Thread(
                        target=self.run_swipe_loop,
                        args=(thread_id_str, thread_id),
                        daemon=True
                    ).start()
                
                # SWIPESTOP COMMAND
                elif text.strip().lower() == '/swipestop':
                    with control_lock:
                        group_swipe_active[thread_id_str] = False
                        group_swipe_target_name.pop(thread_id_str, None)
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🛑 SWIPE MODE STOPPED!")
                
                # STOP SPAM
                elif text.strip().lower() == '/stopspm':
                    with control_lock:
                        group_spam_active[thread_id_str] = False
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🛑 SPAM STOPPED!")
                
                # STOP RENAME
                elif text.strip().lower() == '/stoprename':
                    with control_lock:
                        group_rename_active[thread_id_str] = False
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🛑 BIO CYCLE STOPPED!")
                
                # HELP COMMAND
                elif text.strip().lower() == '/help':
                    help_text = """📋 𝐂𝐎𝐌𝐌𝐀𝐍𝐃𝐒 (BRO)

💬 𝐒𝐏𝐀𝐌 (AGENTS - BRO)
/spam - Start spam bro
/spam <text> - Custom text bro
/stopspm - Stop spam
/agents <1-10> - Set agents bro
/delay <ms> - Set delay bro (50+ ms)

🎭 𝐆𝐂 𝐍𝐀𝐌𝐄 𝐂𝐇𝐀𝐍𝐆𝐄 (BRO)
/rename <name> - Change GC name bro
/stoprename - Stop renaming bro

🎯 𝐒𝐋𝐈𝐃𝐄𝐒𝐏𝐀𝐌 (BRO)
/slidespam <msg> - Reply spam bro
/slidestop - Stop

⚡ 𝐒𝐖𝐈𝐏𝐄 (NO REPLY - BRO)
/swipe <name> - Raid spam bro
/swipestop - Stop swiping bro

🔥 𝐂𝐎𝐌𝐁𝐎 (RENAME+SPAM - BRO)
/setnc <text> - Set rename text bro
/setsp <text> - Set spam text bro
/spnc - Start combo bro
/stopnc - Stop combo bro

🌐 𝐆𝐋𝐎𝐁𝐀𝐋 𝐂𝐎𝐍𝐓𝐑𝐎𝐋 (BRO)
/activategbl - Control all GCs from here bro
/offgbl - Disable global control bro
/announce <msg> - Send to all GCs bro
/leavegc - Leave this GC bro
/leavegbl - Leave all other GCs bro

⚙️ 𝐒𝐄𝐓𝐓𝐈𝐍𝐆𝐒 (BRO)
/speed <0.1-2.0> - Speed multiplier bro
/ping - Bot latency bro
/status - Show bot status bro

👤 𝐀𝐃𝐌𝐈𝐍 𝐂𝐎𝐍𝐓𝐑𝐎𝐋 (BRO)
/sudo @user - Give ADMIN bro
/delsudo @user - Remove ADMIN bro
/listsudo - List admins bro

💬 𝐂𝐇𝐀𝐓 𝐌𝐎𝐃𝐄 (BRO)
/chaton - Activate chat mode bro
/chatoff - Deactivate chat mode bro

🤖 𝐁𝐎𝐓 𝐈𝐍𝐅𝐎 (BRO)
/getallbots - Show all bots bro
/owner - Owner info bro

🛑 𝐒𝐓𝐎𝐏
/stop - Stop all bro"""
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, help_text)
                
                # LIST ADMINS
                elif text.strip().lower() == '/listsudo':
                    if self.bot_num == 1:
                        admin_list = "\n".join([f"👤 {admin}" for admin in OWNER_USERNAMES])
                        self.send_group_message(thread_id, f"📊 ALL ADMINS:\n{admin_list}")
                
                # SET AGENTS
                elif text.strip().lower().startswith('/agents'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1:
                        try:
                            num = int(parts[1].strip())
                            if 1 <= num <= MAX_AGENTS:
                                with control_lock:
                                    group_agents_count[thread_id_str] = num
                                if self.bot_num == 1:
                                    self.send_group_message(thread_id, f"🚀 AGENTS SET TO: {num}")
                            else:
                                if self.bot_num == 1:
                                    self.send_group_message(thread_id, f"❌ Agents must be 1-{MAX_AGENTS}")
                        except ValueError:
                            if self.bot_num == 1:
                                self.send_group_message(thread_id, "❌ /agents <number>")
                
                # SET DELAY
                elif text.strip().lower().startswith('/delay'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1:
                        try:
                            delay_ms = int(parts[1].strip())
                            if delay_ms >= 50:
                                with control_lock:
                                    group_agent_delays[thread_id_str] = delay_ms
                                if self.bot_num == 1:
                                    self.send_group_message(thread_id, f"⏱️ DELAY SET TO: {delay_ms}ms")
                            else:
                                if self.bot_num == 1:
                                    self.send_group_message(thread_id, "❌ Min delay: 50ms")
                        except ValueError:
                            if self.bot_num == 1:
                                self.send_group_message(thread_id, "❌ /delay <milliseconds>")
                
                # SET SPEED COMMAND
                elif text.strip().lower().startswith('/speed'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1:
                        try:
                            speed = float(parts[1].strip())
                            if 0.1 <= speed <= 2.0:
                                with control_lock:
                                    group_speed_multiplier[thread_id_str] = speed
                                if self.bot_num == 1:
                                    self.send_group_message(thread_id, f"⚡ SPEED SET TO: {speed}x")
                            else:
                                if self.bot_num == 1:
                                    self.send_group_message(thread_id, "❌ Speed must be between 0.1 and 2.0")
                        except ValueError:
                            if self.bot_num == 1:
                                self.send_group_message(thread_id, "❌ /speed <0.1-2.0>")
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"⚡ Current speed: {group_speed_multiplier.get(thread_id_str, 1.0)}x")
                
                # PING COMMAND
                elif text.strip().lower() == '/ping':
                    uptime = time.time() - bot_start_time
                    latency = int(uptime * 1000) % 1000
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, f"🏓 PONG! Latency: {latency}ms | Uptime: {int(uptime)}s")
                
                # CHAT ON COMMAND
                elif text.strip().lower() == '/chaton':
                    with control_lock:
                        group_chat_active[thread_id_str] = True
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "💬 CHAT MODE ON! 🔥\n🧠 Sigma energy activated!\nType anything - I'll reply in Hinglish!\n\n❌ All other COMMANDS DISABLED until /chatoff")
                
                # CHAT OFF COMMAND
                elif text.strip().lower() == '/chatoff':
                    with control_lock:
                        group_chat_active[thread_id_str] = False
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "💬 CHAT MODE OFF - Commands enabled again!")
                
                # STOP ALL COMMAND
                elif text.strip().lower() == '/stop':
                    with control_lock:
                        group_spam_active[thread_id_str] = False
                        group_rename_active[thread_id_str] = False
                        group_slidespam_active[thread_id_str] = False
                        group_swipe_active[thread_id_str] = False
                        combo_active[thread_id_str] = False
                        group_chat_active[thread_id_str] = False
                        custom_spam_text.pop(thread_id_str, None)
                        group_target_message.pop(thread_id_str, None)
                        group_swipe_target_name.pop(thread_id_str, None)
                        group_reply_to_message_id.pop(thread_id_str, None)
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🛑 ALL FUNCTIONS STOPPED!")
                
                # ANNOUNCE COMMAND - Send message to all groups
                elif text.strip().lower().startswith('/announce'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1 and parts[1].strip():
                        announce_text = parts[1].strip()
                        if self.bot_num == 1:
                            sent_count = 0
                            for gid in self.monitored_groups.keys():
                                try:
                                    self.send_group_message(gid, f"📢 ANNOUNCEMENT:\n{announce_text}")
                                    sent_count += 1
                                    time.sleep(0.5)
                                except:
                                    pass
                            self.send_group_message(thread_id, f"✅ Announcement sent to {sent_count} groups!")
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "⚠️ Usage: /announce <message>")
                
                # GETALLBOTS COMMAND - Show all bot usernames
                elif text.strip().lower() == '/getallbots':
                    if self.bot_num == 1:
                        active_bots = [acc['username'] for acc in ACCOUNTS if acc.get('username') and acc.get('password')]
                        if active_bots:
                            bot_list = "\n".join([f"🤖 Bot {i+1}: @{u}" for i, u in enumerate(active_bots)])
                            self.send_group_message(thread_id, f"📋 ALL ACTIVE BOTS:\n{bot_list}")
                        else:
                            self.send_group_message(thread_id, "❌ No active bots found!")
                
                # LEAVEGC COMMAND - Leave current group
                elif text.strip().lower() == '/leavegc':
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "👋 Leaving this group... Bye!")
                    try:
                        self.cl.direct_thread_hide(thread_id)
                        with control_lock:
                            self.monitored_groups.pop(thread_id_str, None)
                            self.save_groups()
                        logger.info(f"🤖 Bot {self.bot_num}: Left group {thread_id}")
                    except Exception as e:
                        logger.error(f"🤖 Bot {self.bot_num}: Leave group error: {e}")
                
                # LEAVEGBL COMMAND - Leave all GCs except current
                elif text.strip().lower() == '/leavegbl':
                    if self.bot_num == 1:
                        left_count = 0
                        current_groups = list(self.monitored_groups.keys())
                        for gid in current_groups:
                            if gid != thread_id_str:
                                try:
                                    self.cl.direct_thread_hide(gid)
                                    with control_lock:
                                        self.monitored_groups.pop(gid, None)
                                    left_count += 1
                                    time.sleep(0.3)
                                except:
                                    pass
                        self.save_groups()
                        self.send_group_message(thread_id, f"✅ Left {left_count} other groups! Only staying in this one.")
                
                # ACTIVATEGBL COMMAND - Activate global control from this GC
                elif text.strip().lower() == '/activategbl':
                    with control_lock:
                        global_control_active = True
                        global_control_gc = thread_id_str
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🌐 GLOBAL CONTROL ACTIVATED!\nThis GC now controls all other GCs.\nUse /offgbl to disable.")
                
                # OFFGBL COMMAND - Turn off global control
                elif text.strip().lower() == '/offgbl':
                    with control_lock:
                        global_control_active = False
                        global_control_gc = None
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🔒 Global control DISABLED!")
                
                # SETNC COMMAND - Set rename text for combo
                elif text.strip().lower().startswith('/setnc'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1 and parts[1].strip():
                        nc_text = parts[1].strip()
                        with control_lock:
                            combo_rename_text[thread_id_str] = nc_text
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"✅ Combo rename text set: {nc_text}")
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "⚠️ Usage: /setnc <text>")
                
                # SETSP COMMAND - Set spam text for combo
                elif text.strip().lower().startswith('/setsp'):
                    parts = text.split(' ', 1)
                    if len(parts) > 1 and parts[1].strip():
                        sp_text = parts[1].strip()
                        with control_lock:
                            combo_spam_text[thread_id_str] = sp_text
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"✅ Combo spam text set: {sp_text}")
                    else:
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, "⚠️ Usage: /setsp <text>")
                
                # SPNC COMMAND - Start rename+spam combo
                elif text.strip().lower() == '/spnc':
                    nc = combo_rename_text.get(thread_id_str)
                    sp = combo_spam_text.get(thread_id_str)
                    if nc and sp:
                        with control_lock:
                            combo_active[thread_id_str] = True
                            group_emoji_base[thread_id_str] = nc
                            group_rename_active[thread_id_str] = True
                            custom_spam_text[thread_id_str] = sp
                            group_spam_active[thread_id_str] = True
                        if self.bot_num == 1:
                            self.send_group_message(thread_id, f"🔥 COMBO ACTIVATED!\nRename: {nc}\nSpam: {sp}")
                        threading.Thread(target=self.run_rename_loop, args=(thread_id_str, thread_id), daemon=True).start()
                        threading.Thread(target=self.run_spam_loop, args=(thread_id_str, thread_id), daemon=True).start()
                    else:
                        if self.bot_num == 1:
                            missing = []
                            if not nc:
                                missing.append("rename text (/setnc)")
                            if not sp:
                                missing.append("spam text (/setsp)")
                            self.send_group_message(thread_id, f"⚠️ First set: {', '.join(missing)}")
                
                # STOPNC COMMAND - Stop combo
                elif text.strip().lower() == '/stopnc':
                    with control_lock:
                        combo_active[thread_id_str] = False
                        group_rename_active[thread_id_str] = False
                        group_spam_active[thread_id_str] = False
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "🛑 COMBO STOPPED!")
                
                # STATUS COMMAND - Show bot status
                elif text.strip().lower() == '/status':
                    if self.bot_num == 1:
                        uptime = int(time.time() - bot_start_time)
                        hours = uptime // 3600
                        minutes = (uptime % 3600) // 60
                        seconds = uptime % 60
                        
                        active_bots = len([acc for acc in ACCOUNTS if acc.get('username') and acc.get('password')])
                        total_groups = len(self.monitored_groups)
                        
                        spam_on = "✅" if group_spam_active.get(thread_id_str, False) else "❌"
                        rename_on = "✅" if group_rename_active.get(thread_id_str, False) else "❌"
                        swipe_on = "✅" if group_swipe_active.get(thread_id_str, False) else "❌"
                        slide_on = "✅" if group_slidespam_active.get(thread_id_str, False) else "❌"
                        combo_on = "✅" if combo_active.get(thread_id_str, False) else "❌"
                        gbl_on = "✅" if global_control_active else "❌"
                        
                        status_msg = f"""📊 BOT STATUS

⏱️ Uptime: {hours}h {minutes}m {seconds}s
🤖 Active Bots: {active_bots}
📱 Groups: {total_groups}
👑 Admins: {len(OWNER_USERNAMES)}

📍 THIS GC:
• Spam: {spam_on}
• Rename: {rename_on}
• Swipe: {swipe_on}
• Slidespam: {slide_on}
• Combo: {combo_on}

🌐 Global Control: {gbl_on}"""
                        self.send_group_message(thread_id, status_msg)
                
                # OWNER
                elif text.strip().lower() == '/owner':
                    if self.bot_num == 1:
                        self.send_group_message(thread_id, "@they_knows_aman PAPA JI OWNER HAI MEREE~ 🫶🏻❤️‍🩹")
        
        except Exception as e:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Process message error: {e}")
    
    def run_spam_agent(self, thread_id_str, thread_id, agent_num):
        """Single spam agent worker"""
        while group_spam_active.get(thread_id_str, False):
            try:
                # Check state BEFORE sending (faster stop response)
                if not group_spam_active.get(thread_id_str, False):
                    return
                
                if thread_id_str in custom_spam_text:
                    msg = custom_spam_text[thread_id_str]
                else:
                    msg = SPAM_MESSAGE_1 if agent_num % 2 == 0 else SPAM_MESSAGE_2
                
                self.send_group_message(thread_id, msg)
                delay = group_agent_delays.get(thread_id_str, AGENT_DELAY) / 1000.0
                time.sleep(delay)
                logger.info(f"🤖 Bot {self.bot_num} [AGENT {agent_num}]: 💬 Spam sent")
            except Exception as e:
                logger.error(f"🤖 Bot {self.bot_num} [AGENT {agent_num}]: Spam error: {e}")
                break
    
    def run_spam_loop(self, thread_id_str, thread_id):
        """Launch multiple spam agents"""
        num_agents = group_agents_count.get(thread_id_str, NUM_AGENTS)
        logger.info(f"🤖 Bot {self.bot_num}: 🚀 Launching {num_agents} SPAM AGENTS")
        
        for agent_num in range(num_agents):
            threading.Thread(
                target=self.run_spam_agent,
                args=(thread_id_str, thread_id, agent_num),
                daemon=True
            ).start()
            time.sleep(0.1)
    
    def run_bio_loop(self, thread_id_str):
        """Background bio cycle loop"""
        while group_rename_active.get(thread_id_str, False):
            try:
                if thread_id_str in group_emoji_base:
                    base_text = group_emoji_base[thread_id_str]
                    self.cycle_bio_with_emojis(base_text)
                time.sleep(global_speed * 5)
            except Exception as e:
                logger.error(f"🤖 Bot {self.bot_num}: Bio loop error: {e}")
                break
    
    def run_rename_agent(self, thread_id_str, thread_id, agent_num):
        """Single rename agent worker - cycles through emojis with staggered timing"""
        emoji_cycle = agent_num  # Each agent starts at different emoji
        rename_delay = 5.0  # Rename needs 5 second delays minimum to avoid rate limiting
        
        # Stagger initial delays so agents don't all fire at once
        initial_delay = agent_num * 1.5
        time.sleep(initial_delay)
        
        while group_rename_active.get(thread_id_str, False):
            try:
                # Check state BEFORE rename (faster stop response)
                if not group_rename_active.get(thread_id_str, False):
                    return
                
                if thread_id_str in group_emoji_base:
                    base_text = group_emoji_base[thread_id_str]
                    emoji = HEART_EMOJIS[emoji_cycle % len(HEART_EMOJIS)]
                    new_title = f"{base_text} {emoji}"
                    success = self.rename_thread(thread_id, new_title)
                    emoji_cycle += 1
                    
                    if success:
                        logger.info(f"🤖 Bot {self.bot_num} [RENAME AGENT {agent_num}]: ✏️ Renamed to: {new_title}")
                    
                    time.sleep(rename_delay)
            except Exception as e:
                logger.error(f"🤖 Bot {self.bot_num} [RENAME AGENT {agent_num}]: Rename error: {e}")
                time.sleep(rename_delay)
                break
    
    def run_rename_loop(self, thread_id_str, thread_id):
        """Launch multiple rename agents for fast, safe renaming"""
        num_agents = group_agents_count.get(thread_id_str, NUM_AGENTS)
        logger.info(f"🤖 Bot {self.bot_num}: 🚀 Launching {num_agents} RENAME AGENTS")
        
        for agent_num in range(num_agents):
            threading.Thread(
                target=self.run_rename_agent,
                args=(thread_id_str, thread_id, agent_num),
                daemon=True
            ).start()
            time.sleep(0.1)
    
    def run_slidespam_loop(self, thread_id_str, thread_id):
        """Background slidespam reply loop"""
        while group_slidespam_active.get(thread_id_str, False):
            try:
                # Check state BEFORE sending (faster stop response)
                if not group_slidespam_active.get(thread_id_str, False):
                    return
                
                msg = group_target_message.get(thread_id_str)
                reply_id = group_reply_to_message_id.get(thread_id_str)
                if msg and reply_id:
                    self.send_group_reply(thread_id, msg, reply_id)
                else:
                    self.send_group_message(thread_id, msg or "SLIDESPAM")
                time.sleep(LOOP_DELAY)
            except Exception as e:
                logger.error(f"🤖 Bot {self.bot_num}: Slidespam loop error: {e}")
                break
    
    def run_swipe_loop(self, thread_id_str, thread_id):
        """Background swipe raid text spam loop - prepends target name"""
        while group_swipe_active.get(thread_id_str, False):
            try:
                target_name = group_swipe_target_name.get(thread_id_str, "TARGET")
                
                for raid_msg in RAID_TEXTS:
                    # Check state BEFORE each message (faster stop response)
                    if not group_swipe_active.get(thread_id_str, False):
                        return
                    
                    # Prepend target name to each raid text
                    full_msg = f"{target_name} {raid_msg}"
                    self.send_group_message(thread_id, full_msg)
                    time.sleep(LOOP_DELAY)
            except Exception as e:
                logger.error(f"🤖 Bot {self.bot_num}: Swipe loop error: {e}")
                break
    
    def run_spamimg_loop(self, thread_id_str, thread_id):
        """Background image spam loop - shares the same image repeatedly"""
        loop_count = 0
        max_loops = 100  # Limit to prevent infinite spam
        target_msg_id = group_target_image.get(thread_id_str)
        
        if not target_msg_id:
            logger.error(f"🤖 Bot {self.bot_num}: No image to spam")
            return
        
        # Get the image message once at start
        image_msg = None
        try:
            messages = self.get_group_messages(thread_id, amount=50)
            for msg in messages:
                if getattr(msg, 'id', None) == target_msg_id:
                    image_msg = msg
                    break
        except:
            pass
        
        if not image_msg:
            logger.error(f"🤖 Bot {self.bot_num}: Could not find image message")
            return
        
        # Extract media info from message
        media_id = None
        try:
            # Try to get media ID from message
            if hasattr(image_msg, 'media') and image_msg.media:
                media_id = getattr(image_msg.media, 'id', None)
            elif hasattr(image_msg, 'items') and image_msg.items:
                media_id = getattr(image_msg.items[0], 'id', None)
        except:
            pass
        
        while group_spamimg_active.get(thread_id_str, False) and loop_count < max_loops:
            try:
                speed = group_speed_multiplier.get(thread_id_str, 1.0)
                delay = (LOOP_DELAY / speed) if speed > 0 else LOOP_DELAY
                
                # Try to share the image
                if media_id:
                    try:
                        # Try direct_share method if available
                        if hasattr(self.cl, 'direct_share'):
                            self.cl.direct_share(media_ids=[media_id], thread_ids=[thread_id])
                        elif hasattr(self.cl, 'direct_send'):
                            # Try sending with media info
                            self.cl.direct_send(f"🖼️ IMAGE", thread_ids=[thread_id])
                        logger.info(f"🤖 Bot {self.bot_num}: 📸 Image spam sent ({loop_count + 1})")
                    except Exception as share_err:
                        logger.warning(f"🤖 Bot {self.bot_num}: Share failed: {share_err}")
                        # Send emoji indicator at least
                        self.send_group_message(thread_id, "📸")
                else:
                    # No media ID, send visual indicator
                    self.send_group_message(thread_id, "📸")
                
                loop_count += 1
                time.sleep(delay)
            except Exception as e:
                logger.error(f"🤖 Bot {self.bot_num}: Image spam loop error: {e}")
                break
        
        # Auto stop after max loops
        with control_lock:
            group_spamimg_active[thread_id_str] = False
            group_target_image.pop(thread_id_str, None)
        logger.info(f"🤖 Bot {self.bot_num}: ✅ Image spam completed ({loop_count} messages)")
    
    def polling_loop(self):
        """Main polling loop to listen for messages"""
        logger.info(f"🤖 Bot {self.bot_num}: ✅ Started polling group messages")
        
        if not self.cl:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Not logged in, cannot poll")
            return
        
        error_count = 0
        max_consecutive_errors = 10
        
        try:
            while self.running:
                try:
                    # Get list of threads/groups
                    try:
                        logger.info(f"🤖 Bot {self.bot_num}: 📡 Attempting to fetch group threads...")
                        threads = self.cl.direct_threads(amount=20)
                        
                        if threads is None:
                            logger.warning(f"🤖 Bot {self.bot_num}: ⚠️ API returned None - Instagram might be blocking")
                            time.sleep(30)
                            continue
                            
                        logger.info(f"🤖 Bot {self.bot_num}: ✅ Successfully fetched {len(threads)} group chats")
                        error_count = 0  # Reset on success
                    except Exception as api_err:
                        logger.error(f"🤖 Bot {self.bot_num}: ❌ API ERROR: {type(api_err).__name__}: {str(api_err)}")
                        error_count += 1
                        
                        if error_count >= 3:
                            logger.warning(f"🤖 Bot {self.bot_num}: ⚠️ Multiple API errors. Waiting 60s before retry...")
                            time.sleep(60)
                        else:
                            time.sleep(15)
                        continue
                    
                    for thread in threads:
                        thread_id = thread.id
                        thread_id_str = str(thread_id)
                        
                        # Track this group
                        if thread_id_str not in self.monitored_groups:
                            group_name = getattr(thread, 'thread_title', None) or f"Group {thread_id}"
                            self.add_group(thread_id, group_name)
                        
                        # Build user ID -> username lookup map from thread
                        user_map = {}
                        try:
                            if hasattr(thread, 'users'):
                                for user in thread.users:
                                    user_id = getattr(user, 'pk', None) or getattr(user, 'id', None)
                                    username = getattr(user, 'username', None)
                                    if user_id and username:
                                        user_map[str(user_id)] = username
                        except:
                            pass
                        
                        # Get messages
                        messages = self.get_group_messages(thread_id, amount=5)
                        
                        for message in messages:
                            msg_id = getattr(message, 'id', None)
                            msg_text = getattr(message, 'text', '')
                            
                            try:
                                msg_id_int = int(msg_id) if msg_id else 0
                                if msg_id_int and msg_id_int > self.last_message_id:
                                    self.last_message_id = msg_id_int
                                else:
                                    continue
                            except (ValueError, TypeError):
                                continue
                            
                            # Get sender username from multiple sources
                            sender_username = 'unknown'
                            
                            # Try 1: Direct user.username from message
                            try:
                                if hasattr(message, 'user') and hasattr(message.user, 'username'):
                                    sender_username = str(message.user.username)
                            except:
                                pass
                            
                            # Try 2: User ID lookup using thread user map
                            if sender_username == 'unknown':
                                try:
                                    user_id = getattr(message, 'user_id', None) or getattr(message, 'from_id', None)
                                    if user_id:
                                        sender_username = user_map.get(str(user_id), 'unknown')
                                except:
                                    pass
                            
                            # Try 3: Direct from_id in user map
                            if sender_username == 'unknown':
                                try:
                                    if hasattr(message, 'from_id'):
                                        sender_username = user_map.get(str(message.from_id), str(message.from_id))
                                except:
                                    pass
                            
                            # Log all incoming messages for debug
                            logger.info(f"🤖 Bot {self.bot_num}: 📩 Message from {sender_username}: {msg_text[:50]}")
                            
                            # Process message
                            self.process_message(message, thread_id, sender_username)
                            
                            # Start background loops if needed
                            if group_spam_active.get(thread_id_str, False):
                                threading.Thread(target=self.run_spam_loop, args=(thread_id_str, thread_id), daemon=True).start()
                            
                            if group_rename_active.get(thread_id_str, False):
                                threading.Thread(target=self.run_rename_loop, args=(thread_id_str, thread_id), daemon=True).start()
                            
                            if group_slidespam_active.get(thread_id_str, False):
                                threading.Thread(target=self.run_slidespam_loop, args=(thread_id_str, thread_id), daemon=True).start()
                            
                            if group_swipe_active.get(thread_id_str, False):
                                threading.Thread(target=self.run_swipe_loop, args=(thread_id_str, thread_id), daemon=True).start()
                            
                            if group_spamimg_active.get(thread_id_str, False):
                                threading.Thread(target=self.run_spamimg_loop, args=(thread_id_str, thread_id), daemon=True).start()
                    
                    time.sleep(15)  # Poll every 15 seconds to avoid API blocking
                
                except LoginRequired:
                    logger.error(f"🤖 Bot {self.bot_num}: ❌ Login session expired!")
                    error_count = max_consecutive_errors
                    break
                
                except Exception as e:
                    error_count += 1
                    error_msg = str(e)
                    
                    # Check for rate limiting / Instagram server issues
                    if "500" in error_msg or "too many" in error_msg.lower():
                        backoff_time = min(15 + (error_count * 3), 60)
                        logger.warning(f"🤖 Bot {self.bot_num}: ⚠️ Instagram API issue (error {error_count}/{max_consecutive_errors}), backing off {backoff_time}s...")
                        time.sleep(backoff_time)
                    else:
                        logger.error(f"🤖 Bot {self.bot_num}: Polling error ({error_count}/{max_consecutive_errors}): {e}")
                        time.sleep(10)
                    
                    # Stop polling if too many consecutive errors
                    if error_count >= max_consecutive_errors:
                        logger.error(f"🤖 Bot {self.bot_num}: 🛑 Too many polling errors, stopping...")
                        break
        
        except KeyboardInterrupt:
            logger.info(f"🤖 Bot {self.bot_num}: 🛑 Polling stopped")
            self.running = False
    
    def run(self):
        """Main bot run method"""
        if not self.cl:
            logger.error(f"🤖 Bot {self.bot_num}: ❌ Login failed, cannot run")
            return
        
        logger.info(f"✓ Bot {self.bot_num}: Instagram group bot ready")
        self.polling_loop()


def main():
    """Main entry point"""
    load_admins()
    
    logger.info("=" * 60)
    logger.info("🔥 INSTAGRAM GROUP BOT CONTROLLER 🔥")
    logger.info("=" * 60)
    logger.info(f"🔐 {WATERMARK}")
    
    # Filter valid accounts (skip placeholder accounts)
    active_accounts = [acc for acc in ACCOUNTS if acc.get('username') and acc.get('password') and '#' not in acc.get('username', '') and '#' not in acc.get('password', '')]
    
    if not active_accounts:
        logger.error("❌ No valid accounts configured!")
        logger.info("📝 Add your Instagram accounts in the ACCOUNTS list at the top of the file")
        logger.info("   Format: {\"username\": \"your_username\", \"password\": \"your_password\"}")
        return
    
    active_bots_count = len(active_accounts)
    
    logger.info(f"🤖 Active Accounts: {active_bots_count} out of {len(ACCOUNTS)}")
    logger.info(f"Commands (BRO): /spam | /rename | /slidespam | /swipe | /chaton | /chatoff | /help | /sudo | /listsudo | /owner | /stop")
    logger.info("=" * 60)
    logger.info("")
    
    threads = []
    for bot_index, account in enumerate(active_accounts):
        bot_num = bot_index + 1
        bot = InstagramBotGroup(
            bot_num=bot_num,
            username=account['username'],
            password=account['password'],
            active_bots_count=active_bots_count,
            bot_index=bot_index
        )
        thread = threading.Thread(target=bot.run, daemon=False)
        threads.append(thread)
        thread.start()
        time.sleep(0.5)
    
    # Keep main thread alive indefinitely
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("🛑 Shutting down all bots...")


if __name__ == "__main__":
    main()
