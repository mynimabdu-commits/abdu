#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===================================================
   POCKET OPTION PROFESSIONAL SCALPER - REPLIT EDITION
===================================================
"""

import asyncio
import time
import json
import logging
import sys
from datetime import datetime
from typing import Optional, Dict, List, Tuple
from collections import deque
import os

# محاولة استيراد المكتبات مع معالجة الأخطاء
try:
    from colorama import init, Fore, Back, Style
    init(autoreset=True)
    COLORS_AVAILABLE = True
except ImportError:
    COLORS_AVAILABLE = False
    # إنشاء كلاسات بديلة للألوان
    class Fore:
        RED = ''; GREEN = ''; YELLOW = ''; BLUE = ''; MAGENTA = ''; CYAN = ''; WHITE = ''; RESET = ''
    class Style:
        RESET_ALL = ''

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

# المكتبة الرئيسية - قد تحتاج لتثبيتها
try:
    from BinaryOptionsToolsV2.pocketoption import PocketOptionAsync
    from BinaryOptionsToolsV2.tracing import start_logs
    BOT_AVAILABLE = True
except ImportError:
    BOT_AVAILABLE = False
    print("⚠️  المكتبة الرئيسية غير مثبتة. جاري محاولة التثبيت...")
    os.system('poetry add binaryoptionstoolsv2')
    print("🔄 يرجى إعادة تشغيل البرنامج بعد التثبيت")
    sys.exit(1)

# ===================================================
# إعدادات التسجيل
# ===================================================
if BOT_AVAILABLE:
    try:
        start_logs(path="logs/", level="DEBUG", terminal=True)
    except:
        pass

logger = logging.getLogger("PocketOptionReplit")
logger.setLevel(logging.INFO)

# ===================================================
# الإعدادات مع SSID الخاص بك
# ===================================================
@dataclass
class Config:
    """جميع إعدادات البوت - معدلة لـ Replit"""
    
    SSID: str = '42["auth",{"session":"egtqrqpg3ep8hgthtj1dp5tpra","isDemo":1,"uid":118254385,"platform":3,"isFastHistory":true,"isOptimized":true}]'
    IS_DEMO: bool = True
    
    # إعدادات التداول
    BASE_AMOUNT: float = 1.0  # ابدأ بمبلغ صغير
    MAX_AMOUNT: float = 20.0
    TRADE_DURATION: int = 3
    CANDLE_PERIOD: int = 10
    
    # إعدادات التحليل
    FAST_EMA: int = 3
    SLOW_EMA: int = 7
    RSI_PERIOD: int = 5
    RSI_OVERBOUGHT: float = 75.0
    RSI_OVERSOLD: float = 25.0
    
    # إعدادات الثغرات
    MIN_WICK_RATIO: float = 0.55
    MIN_SPIKE_PERCENT: float = 0.00025
    VOLUME_SPIKE_MULTIPLIER: float = 1.8
    
    # إعدادات المخاطرة
    MAX_CONSECUTIVE_LOSSES: int = 2  # أقل لـ Replit
    COOLDOWN_AFTER_LOSS: int = 30
    DAILY_LOSS_LIMIT: float = 20.0
    DAILY_PROFIT_TARGET: float = 40.0
    
    MAX_CANDLES_HISTORY: int = 50  # أقل لتوفير الذاكرة
    RECONNECT_DELAY: int = 5

# ===================================================
# دوال مساعدة للطباعة الملونة
# ===================================================
def print_color(text, color="WHITE"):
    """طباعة ملونة آمنة لـ Replit"""
    if COLORS_AVAILABLE:
        color_map = {
            "RED": Fore.RED,
            "GREEN": Fore.GREEN,
            "YELLOW": Fore.YELLOW,
            "BLUE": Fore.BLUE,
            "MAGENTA": Fore.MAGENTA,
            "CYAN": Fore.CYAN,
            "WHITE": Fore.WHITE
        }
        print(f"{color_map.get(color.upper(), Fore.WHITE)}{text}{Style.RESET_ALL}")
    else:
        print(text)

# ===================================================
# الكلاسات المساعدة
# ===================================================
@dataclass
class Candle:
    """شمعة واحدة"""
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    
    @property
    def body_size(self) -> float:
        return abs(self.close - self.open)
    
    @property
    def upper_wick(self) -> float:
        return self.high - max(self.open, self.close)
    
    @property
    def lower_wick(self) -> float:
        return min(self.open, self.close) - self.low

@dataclass
class Signal:
    """إشارة تداول"""
    direction: str
    confidence: float
    reason: str
    asset: str
    timestamp: int
    amount: float

# ===================================================
# المحرك الرئيسي المبسط
# ===================================================
class PocketOptionReplitBot:
    """نسخة مبسطة للعمل في Replit"""
    
    def __init__(self, config: Config):
        self.config = config
        self.client = None
        self.connected = False
        self.running = False
        
        self.candles: Dict[str, deque] = {}
        self.trades = []
        self.consecutive_losses = 0
        self.daily_pnl = 0.0
        self.last_trade_time = 0
        
        self.print_banner()
        
    def print_banner(self):
        """طباعة شعار البوت"""
        print_color("="*60, "CYAN")
        print_color("   POCKET OPTION BOT - REPLIT EDITION", "GREEN")
        print_color("="*60, "CYAN")
        print_color(f"   📊 الحساب: {'تجريبي' if self.config.IS_DEMO else 'حقيقي'}", "YELLOW")
        print_color(f"   ⏱️  مدة الصفقة: {self.config.TRADE_DURATION} ثواني", "YELLOW")
        print_color(f"   💰 المبلغ الأساسي: ${self.config.BASE_AMOUNT}", "YELLOW")
        print_color("="*60, "CYAN")
        print("")
        
    async def connect(self):
        """الاتصال بالمنصة"""
        try:
            print_color("🔄 جاري الاتصال بـ Pocket Option...", "YELLOW")
            
            self.client = PocketOptionAsync(
                ssid=self.config.SSID,
                is_demo=self.config.IS_DEMO
            )
            
            await self.client.connect()
            self.connected = True
            
            balance = await self.client.balance()
            print_color(f"✅ تم الاتصال بنجاح! الرصيد: ${balance:.2f}", "GREEN")
            
            # أصول مبسطة
            self.active_assets = [
                "EURUSD_otc",
                "GBPUSD_otc",
            ]
            
            return True
            
        except Exception as e:
            print_color(f"❌ فشل الاتصال: {e}", "RED")
            return False
    
    async def subscribe_to_asset(self, asset: str):
        """الاشتراك في أصل"""
        try:
            print_color(f"📡 جاري الاشتراك في {asset}...", "CYAN")
            
            if asset not in self.candles:
                self.candles[asset] = deque(maxlen=self.config.MAX_CANDLES_HISTORY)
            
            stream = self.client.subscribe_symbol_timed(
                asset=asset,
                period=self.config.CANDLE_PERIOD
            )
            
            async for candle_data in stream:
                if not self.running:
                    break
                
                candle = Candle(
                    time=candle_data['time'],
                    open=float(candle_data['open']),
                    high=float(candle_data['high']),
                    low=float(candle_data['low']),
                    close=float(candle_data['close']),
                    volume=float(candle_data.get('volume', 0))
                )
                
                self.candles[asset].append(candle)
                await self.analyze_signals(asset, candle)
                
        except Exception as e:
            print_color(f"❌ خطأ في {asset}: {e}", "RED")
            await asyncio.sleep(self.config.RECONNECT_DELAY)
            if self.running:
                asyncio.create_task(self.subscribe_to_asset(asset))
    
    # دوال التحليل المبسطة
    def detect_spike(self, asset: str) -> Tuple[bool, float, str]:
        """كشف السبيك - نسخة مبسطة"""
        if asset not in self.candles or len(self.candles[asset]) < 3:
            return False, 0.0, ""
        
        candles = list(self.candles[asset])
        last = candles[-1]
        prev = candles[-2]
        prev2 = candles[-3]
        
        change_pct = abs((last.close - prev.close) / prev.close) if prev.close != 0 else 0
        
        if change_pct < self.config.MIN_SPIKE_PERCENT:
            return False, change_pct, ""
        
        if last.close > prev.close and prev.close < prev2.close:
            return True, change_pct, "call"
        elif last.close < prev.close and prev.close > prev2.close:
            return True, change_pct, "put"
        
        return False, change_pct, ""
    
    def can_trade(self) -> bool:
        """التحقق من إمكانية التداول"""
        if not self.running or not self.connected:
            return False
        
        if self.consecutive_losses >= self.config.MAX_CONSECUTIVE_LOSSES:
            return False
        
        if time.time() - self.last_trade_time < 5:  # 5 ثواني بين الصفقات
            return False
        
        return True
    
    def calculate_amount(self) -> float:
        """حساب مبلغ الصفقة"""
        if self.consecutive_losses == 0:
            return self.config.BASE_AMOUNT
        else:
            multiplier = 2 ** self.consecutive_losses
            amount = self.config.BASE_AMOUNT * multiplier
            return min(amount, self.config.MAX_AMOUNT)
    
    async def analyze_signals(self, asset: str, latest_candle: Candle):
        """تحليل مبسط للإشارات"""
        if not self.can_trade():
            return
        
        is_spike, spike_pct, spike_dir = self.detect_spike(asset)
        
        if is_spike and spike_pct > 0:
            confidence = 70 + (spike_pct * 10000)
            signal = Signal(
                direction=spike_dir,
                confidence=min(confidence, 90),
                reason=f"⚡ سبيك {spike_pct*100:.3f}%",
                asset=asset,
                timestamp=int(time.time()),
                amount=self.calculate_amount()
            )
            
            if signal.confidence >= 70:
                await self.execute_signal(signal)
    
    async def execute_signal(self, signal: Signal):
        """تنفيذ الصفقة"""
        print_color(f"\n{'='*50}", "MAGENTA")
        print_color(f"🎯 إشارة تداول", "CYAN")
        print_color(f"   الأصل: {signal.asset}", "YELLOW")
        print_color(f"   الاتجاه: {signal.direction.upper()}", "GREEN" if signal.direction=='call' else "RED")
        print_color(f"   الثقة: {signal.confidence:.1f}%", "CYAN")
        print_color(f"   السبب: {signal.reason}", "YELLOW")
        print_color(f"   المبلغ: ${signal.amount:.2f}", "GREEN")
        print_color(f"{'='*50}\n", "MAGENTA")
        
        try:
            if signal.direction.lower() == "call":
                order_id, deal = await self.client.buy(
                    asset=signal.asset,
                    amount=signal.amount,
                    time=self.config.TRADE_DURATION
                )
            else:
                order_id, deal = await self.client.sell(
                    asset=signal.asset,
                    amount=signal.amount,
                    time=self.config.TRADE_DURATION
                )
            
            self.last_trade_time = time.time()
            
            # انتظار النتيجة
            await asyncio.sleep(self.config.TRADE_DURATION + 2)
            
            result = await self.client.check_win(order_id)
            
            if result['result'] == 'win':
                profit = result.get('profit', 0)
                self.consecutive_losses = 0
                self.daily_pnl += profit
                print_color(f"💰 صفقة رابحة! +${profit:.2f}", "GREEN")
            elif result['result'] == 'loss':
                self.consecutive_losses += 1
                self.daily_pnl -= signal.amount
                print_color(f"💸 صفقة خاسرة! -${signal.amount:.2f}", "RED")
            else:
                self.consecutive_losses = 0
                print_color(f"🤝 تعادل", "YELLOW")
            
            # عرض الملخص
            print_color(f"📊 الرصيد اليومي: ${self.daily_pnl:.2f} | الخسائر المتتالية: {self.consecutive_losses}", "CYAN")
            
        except Exception as e:
            print_color(f"❌ خطأ في التنفيذ: {e}", "RED")
    
    async def run(self):
        """تشغيل البوت"""
        self.running = True
        
        print_color("🚀 جاري تشغيل البوت...", "GREEN")
        
        if not await self.connect():
            return
        
        # الاشتراك في أصل واحد فقط (للبساطة)
        await self.subscribe_to_asset("EURUSD_otc")

# ===================================================
# نقطة البداية
# ===================================================
async def main():
    """الدالة الرئيسية"""
    
    print_color("\n📋 بدء تشغيل البوت في Replit...", "CYAN")
    
    config = Config()
    bot = PocketOptionReplitBot(config)
    
    try:
        await bot.run()
    except KeyboardInterrupt:
        print_color("\n👋 تم إيقاف البوت بواسطة المستخدم", "YELLOW")
    except Exception as e:
        print_color(f"❌ خطأ غير متوقع: {e}", "RED")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
