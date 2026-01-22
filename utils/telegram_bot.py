import requests
from pathlib import Path
import logging
from typing import Optional, Dict, Any
import time
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class TelegramBot:
    def __init__(self, bot_token: str = None, chat_id: str = None):
        """
        Initialize Telegram bot
        
        Args:
            bot_token: Telegram Bot Token (from @BotFather)
            chat_id: Telegram Chat ID (from @userinfobot)
        """
        # Load from environment or use defaults
        self.bot_token = bot_token or "YOUR_BOT_TOKEN"  # Ganti dengan token bot Anda
        self.chat_id = chat_id or "YOUR_CHAT_ID"        # Ganti dengan chat ID Anda
        
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        self.session = requests.Session()
        self.session.timeout = 30
        
        # Test connection
        self._test_connection()
    
    def _test_connection(self) -> bool:
        """Test Telegram API connection"""
        try:
            url = f"{self.base_url}/getMe"
            response = self.session.get(url)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    bot_name = data['result']['first_name']
                    logger.info(f"Telegram Bot connected: @{bot_name}")
                    return True
                else:
                    logger.error(f"Telegram API error: {data.get('description')}")
            else:
                logger.error(f"HTTP error: {response.status_code}")
                
        except requests.exceptions.ConnectionError:
            logger.error("Cannot connect to Telegram API. Check internet connection.")
        except Exception as e:
            logger.error(f"Error testing connection: {e}")
        
        return False
    
    def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """
        Send message to Telegram
        
        Args:
            text: Message text
            parse_mode: HTML or Markdown
        
        Returns:
            bool: Success status
        """
        try:
            url = f"{self.base_url}/sendMessage"
            payload = {
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": parse_mode,
                "disable_web_page_preview": True
            }
            
            response = self.session.post(url, json=payload)
            
            if response.status_code == 200:
                logger.info("Message sent successfully")
                return True
            else:
                error_data = response.json()
                logger.error(f"Failed to send message: {error_data.get('description')}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error sending message: {e}")
        except Exception as e:
            logger.error(f"Error sending message: {e}")
        
        return False
    
    def send_document(self, file_path: Path, caption: str = "") -> bool:
        """
        Send document (PDF, Excel, Image) to Telegram
        
        Args:
            file_path: Path to file
            caption: File caption
        
        Returns:
            bool: Success status
        """
        if not file_path.exists():
            logger.error(f"File not found: {file_path}")
            return False
        
        try:
            url = f"{self.base_url}/sendDocument"
            
            with open(file_path, 'rb') as file:
                files = {
                    'document': (file_path.name, file)
                }
                data = {
                    'chat_id': self.chat_id,
                    'caption': caption[:1024],  # Telegram limit
                    'parse_mode': 'HTML'
                }
                
                response = self.session.post(url, files=files, data=data)
            
            if response.status_code == 200:
                logger.info(f"Document sent: {file_path.name}")
                return True
            else:
                error_data = response.json()
                logger.error(f"Failed to send document: {error_data.get('description')}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error sending document: {e}")
        except Exception as e:
            logger.error(f"Error sending document: {e}")
        
        return False
    
    def send_photo(self, image_path: Path, caption: str = "") -> bool:
        """
        Send photo to Telegram
        
        Args:
            image_path: Path to image file
            caption: Photo caption
        
        Returns:
            bool: Success status
        """
        if not image_path.exists():
            logger.error(f"Image not found: {image_path}")
            return False
        
        try:
            url = f"{self.base_url}/sendPhoto"
            
            with open(image_path, 'rb') as file:
                files = {
                    'photo': (image_path.name, file)
                }
                data = {
                    'chat_id': self.chat_id,
                    'caption': caption[:1024],
                    'parse_mode': 'HTML'
                }
                
                response = self.session.post(url, files=files, data=data)
            
            if response.status_code == 200:
                logger.info(f"Photo sent: {image_path.name}")
                return True
            else:
                error_data = response.json()
                logger.error(f"Failed to send photo: {error_data.get('description')}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error sending photo: {e}")
        except Exception as e:
            logger.error(f"Error sending photo: {e}")
        
        return False
    
    def send_notification(self, message: str, notification_type: str = "info") -> bool:
        """
        Send formatted notification
        
        Args:
            message: Notification message
            notification_type: info, success, warning, error
        
        Returns:
            bool: Success status
        """
        # Emojis based on notification type
        emojis = {
            "info": "ℹ️",
            "success": "✅",
            "warning": "⚠️",
            "error": "❌",
            "transaction": "💰",
            "restock": "📦",
            "report": "📊"
        }
        
        emoji = emojis.get(notification_type, "📢")
        timestamp = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
        
        formatted_message = f"""
{emoji} <b>NOTIFIKASI POS</b>
━━━━━━━━━━━━━━━
{message}
━━━━━━━━━━━━━━━
<code>{timestamp}</code>
"""
        
        return self.send_message(formatted_message)
    
    def send_transaction_notification(self, transaction: Dict[str, Any]) -> bool:
        """Send transaction notification"""
        try:
            items_text = ""
            for item in transaction['items']:
                items_text += f"  • {item['nama']} x{item['quantity']} = Rp {item['subtotal']:,.0f}\n"
            
            message = f"""
<b>💰 TRANSAKSI BARU</b>
━━━━━━━━━━━━━━━
<b>ID:</b> <code>{transaction['transaction_id']}</code>
<b>Waktu:</b> {datetime.fromisoformat(transaction['created_at'].replace('Z', '+00:00')).strftime('%d/%m/%Y %H:%M')}
<b>Total:</b> Rp {transaction['total_amount']:,.0f}
<b>Bayar:</b> Rp {transaction['amount_paid']:,.0f}
<b>Kembali:</b> Rp {transaction['change']:,.0f}
<b>Metode:</b> {transaction['payment_method'].upper()}
━━━━━━━━━━━━━━━
<b>ITEM:</b>
{items_text}━━━━━━━━━━━━━━━
<b>Kasir:</b> System
"""
            
            return self.send_message(message)
        except Exception as e:
            logger.error(f"Error creating transaction notification: {e}")
            return False
    
    def send_restock_notification(self, restock_data: Dict[str, Any]) -> bool:
        """Send restock notification"""
        try:
            message = f"""
<b>📦 RESTOCK BARANG</b>
━━━━━━━━━━━━━━━
<b>Produk:</b> {restock_data['product_name']}
<b>Jumlah:</b> +{restock_data['quantity']}
<b>Stok Lama:</b> {restock_data['old_stock']}
<b>Stok Baru:</b> {restock_data['new_stock']}
<b>Catatan:</b> {restock_data.get('note', '-')}
<b>Waktu:</b> {datetime.fromisoformat(restock_data['created_at'].replace('Z', '+00:00')).strftime('%d/%m/%Y %H:%M')}
━━━━━━━━━━━━━━━
<b>Operator:</b> System
"""
            
            return self.send_message(message)
        except Exception as e:
            logger.error(f"Error creating restock notification: {e}")
            return False
    
    def send_daily_report(self, report_data: Dict[str, Any]) -> bool:
        """Send daily report"""
        try:
            message = f"""
<b>📊 LAPORAN HARIAN</b>
━━━━━━━━━━━━━━━
<b>Tanggal:</b> {report_data['date']}
<b>Transaksi:</b> {report_data['transaction_count']}
<b>Pendapatan:</b> Rp {report_data['income']:,.0f}
<b>Rata-rata/Transaksi:</b> Rp {report_data['avg_transaction']:,.0f}
<b>Produk Terjual:</b> {report_data['items_sold']}
━━━━━━━━━━━━━━━
<b>Metode Pembayaran:</b>
"""
            
            for method, count in report_data['payment_methods'].items():
                percentage = (count / report_data['transaction_count'] * 100) if report_data['transaction_count'] > 0 else 0
                message += f"  • {method}: {count} ({percentage:.1f}%)\n"
            
            message += f"""━━━━━━━━━━━━━━━
<b>Stok Menipis:</b> {report_data['low_stock_count']}
<b>Status:</b> {report_data['status']}
"""
            
            return self.send_message(message)
        except Exception as e:
            logger.error(f"Error creating daily report: {e}")
            return False
    
    def backup_database(self, data_dir: Path) -> bool:
        """
        Backup database files to Telegram
        
        Args:
            data_dir: Path to data directory
        
        Returns:
            bool: Success status
        """
        try:
            backup_files = []
            
            # Find all JSON files
            for json_file in data_dir.glob("*.json"):
                # Create backup with timestamp
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_name = f"backup_{json_file.stem}_{timestamp}.json"
                backup_path = data_dir / backup_name
                
                # Copy file
                import shutil
                shutil.copy2(json_file, backup_path)
                backup_files.append(backup_path)
            
            # Send backup files
            success = True
            for backup_file in backup_files:
                caption = f"🔒 BACKUP DATA: {backup_file.name}"
                if not self.send_document(backup_file, caption):
                    success = False
                
                # Clean up backup file
                backup_file.unlink()
            
            if success:
                logger.info("Database backup sent successfully")
            else:
                logger.warning("Some backup files failed to send")
            
            return success
            
        except Exception as e:
            logger.error(f"Error backing up database: {e}")
            return False
    
    def get_updates(self, offset: int = None, timeout: int = 30) -> Optional[Dict]:
        """
        Get bot updates (for future use if needed)
        
        Args:
            offset: Last update ID
            timeout: Long polling timeout
        
        Returns:
            dict: Updates data
        """
        try:
            url = f"{self.base_url}/getUpdates"
            params = {
                "timeout": timeout,
                "allowed_updates": ["message"]
            }
            
            if offset:
                params["offset"] = offset
            
            response = self.session.get(url, params=params)
            
            if response.status_code == 200:
                return response.json()
                
        except Exception as e:
            logger.error(f"Error getting updates: {e}")
        
        return None
