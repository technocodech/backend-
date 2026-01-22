import os
import json
import uvicorn
from datetime import datetime, date
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, validator
import uuid

# Import utility modules
from utils.json_handler import JSONHandler
from utils.pdf_generator import PDFGenerator
from utils.excel_generator import ExcelGenerator
from utils.telegram_bot import TelegramBot

# Initialize FastAPI app
app = FastAPI(
    title="POS Retail API",
    description="API untuk sistem POS Retail tanpa login dan database",
    version="1.0.0",
    docs_url=None,  # Disable docs in production
    redoc_url=None
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize data directories
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Initialize JSON handlers
products_handler = JSONHandler(DATA_DIR / "products.json")
transactions_handler = JSONHandler(DATA_DIR / "transactions.json")
restock_handler = JSONHandler(DATA_DIR / "restock_history.json")

# Initialize utilities
pdf_generator = PDFGenerator()
excel_generator = ExcelGenerator()
telegram_bot = TelegramBot()

# Pydantic models
class ProductBase(BaseModel):
    nama: str
    kategori: str
    harga_beli: float
    harga_jual: float
    stok: int
    stok_minimum: int
    
    @validator('kategori')
    def validate_kategori(cls, v):
        valid_categories = ['makanan', 'minuman', 'sembako', 'jajan']
        if v not in valid_categories:
            raise ValueError(f'Kategori harus salah satu dari: {", ".join(valid_categories)}')
        return v
    
    @validator('harga_jual')
    def validate_harga_jual(cls, v, values):
        if 'harga_beli' in values and v <= values['harga_beli']:
            raise ValueError('Harga jual harus lebih besar dari harga beli')
        return v

class ProductCreate(ProductBase):
    pass

class ProductResponse(ProductBase):
    id: str
    created_at: str
    updated_at: str

class CartItem(BaseModel):
    product_id: str
    nama: str
    harga: float
    quantity: int
    subtotal: float

class TransactionCreate(BaseModel):
    items: List[CartItem]
    payment_method: str
    amount_paid: float
    total_amount: float
    change: float

class TransactionResponse(BaseModel):
    id: str
    transaction_id: str
    items: List[Dict[str, Any]]
    total_amount: float
    payment_method: str
    amount_paid: float
    change: float
    created_at: str

class RestockCreate(BaseModel):
    product_id: str
    quantity: int
    note: Optional[str] = None

class ReportFilter(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    kategori: Optional[str] = None

# Health check endpoint
@app.get("/api/health")
async def health_check():
    return JSONResponse(
        status_code=200,
        content={
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "service": "pos-retail-api"
        }
    )

# Product endpoints
@app.get("/api/products")
async def get_products(kategori: Optional[str] = None, search: Optional[str] = None):
    try:
        products = products_handler.read()
        
        if kategori and kategori != 'semua':
            products = [p for p in products if p.get('kategori') == kategori]
        
        if search:
            search_lower = search.lower()
            products = [
                p for p in products 
                if search_lower in p.get('nama', '').lower() or 
                search_lower in p.get('id', '').lower()
            ]
        
        return JSONResponse(content={"products": products})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/products")
async def create_product(product: ProductCreate, background_tasks: BackgroundTasks):
    try:
        products = products_handler.read()
        
        # Generate product ID
        product_id = f"PROD-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
        
        new_product = {
            "id": product_id,
            "nama": product.nama,
            "kategori": product.kategori,
            "harga_beli": product.harga_beli,
            "harga_jual": product.harga_jual,
            "stok": product.stok,
            "stok_minimum": product.stok_minimum,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        
        products.append(new_product)
        products_handler.write(products)
        
        # Send Telegram notification
        background_tasks.add_task(
            telegram_bot.send_notification,
            f"📦 Produk Baru\n"
            f"Nama: {product.nama}\n"
            f"Kategori: {product.kategori}\n"
            f"Stok Awal: {product.stok}\n"
            f"Harga Jual: Rp {product.harga_jual:,.0f}"
        )
        
        return JSONResponse(
            status_code=201,
            content={
                "message": "Produk berhasil ditambahkan",
                "product": new_product
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/products/{product_id}")
async def update_product(product_id: str, product_data: dict):
    try:
        products = products_handler.read()
        
        for i, product in enumerate(products):
            if product.get('id') == product_id:
                # Update product
                products[i].update({
                    **product_data,
                    "updated_at": datetime.now().isoformat()
                })
                products_handler.write(products)
                
                return JSONResponse(content={
                    "message": "Produk berhasil diperbarui",
                    "product": products[i]
                })
        
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Transaction endpoints
@app.get("/api/transactions")
async def get_transactions(start_date: Optional[str] = None, end_date: Optional[str] = None):
    try:
        transactions = transactions_handler.read()
        
        if start_date:
            start_date_obj = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
            transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) >= start_date_obj]
        
        if end_date:
            end_date_obj = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
            transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) <= end_date_obj]
        
        return JSONResponse(content={"transactions": transactions})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/transactions")
async def create_transaction(transaction: TransactionCreate, background_tasks: BackgroundTasks):
    try:
        # Generate transaction ID
        transaction_id = f"TRX-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        
        new_transaction = {
            "id": str(uuid.uuid4()),
            "transaction_id": transaction_id,
            "items": [item.dict() for item in transaction.items],
            "total_amount": transaction.total_amount,
            "payment_method": transaction.payment_method,
            "amount_paid": transaction.amount_paid,
            "change": transaction.change,
            "created_at": datetime.now().isoformat()
        }
        
        # Update product stocks
        products = products_handler.read()
        for cart_item in transaction.items:
            for product in products:
                if product.get('id') == cart_item.product_id:
                    new_stock = product.get('stok', 0) - cart_item.quantity
                    if new_stock < 0:
                        raise HTTPException(
                            status_code=400, 
                            detail=f"Stok {cart_item.nama} tidak cukup"
                        )
                    product['stok'] = new_stock
                    product['updated_at'] = datetime.now().isoformat()
                    break
        
        # Save transaction and update products
        transactions_handler.append(new_transaction)
        products_handler.write(products)
        
        # Send Telegram notification
        background_tasks.add_task(
            telegram_bot.send_notification,
            f"💰 Transaksi Baru\n"
            f"ID: {transaction_id}\n"
            f"Total: Rp {transaction.total_amount:,.0f}\n"
            f"Metode: {transaction.payment_method}\n"
            f"Item: {len(transaction.items)}"
        )
        
        return JSONResponse(
            status_code=201,
            content={
                "message": "Transaksi berhasil",
                "transaction": new_transaction
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Tambahkan setelah endpoint yang sudah ada

# Report endpoints
@app.post("/api/reports/transactions")
async def generate_transaction_report(filter: ReportFilter):
    try:
        transactions = transactions_handler.read()
        
        # Apply filters
        if filter.start_date:
            start = datetime.fromisoformat(filter.start_date + "T00:00:00")
            transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) >= start]
        
        if filter.end_date:
            end = datetime.fromisoformat(filter.end_date + "T23:59:59")
            transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) <= end]
        
        if filter.kategori:
            # Filter transactions containing products of specified category
            products = products_handler.read()
            category_product_ids = [p['id'] for p in products if p['kategori'] == filter.kategori]
            
            filtered_transactions = []
            for transaction in transactions:
                transaction_product_ids = [item['product_id'] for item in transaction['items']]
                if any(pid in category_product_ids for pid in transaction_product_ids):
                    filtered_transactions.append(transaction)
            
            transactions = filtered_transactions
        
        return JSONResponse(content={
            "success": True,
            "data": transactions,
            "summary": {
                "total_transactions": len(transactions),
                "total_income": sum(t['total_amount'] for t in transactions),
                "average_transaction": sum(t['total_amount'] for t in transactions) / len(transactions) if transactions else 0
            }
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/reports/products")
async def generate_product_report(filter: ReportFilter):
    try:
        products = products_handler.read()
        
        # Apply filters
        if filter.kategori and filter.kategori != 'semua':
            products = [p for p in products if p['kategori'] == filter.kategori]
        
        return JSONResponse(content={
            "success": True,
            "data": products,
            "summary": {
                "total_products": len(products),
                "total_stock": sum(p['stok'] for p in products),
                "total_value": sum(p['harga_jual'] * p['stok'] for p in products),
                "low_stock_count": sum(1 for p in products if p['stok'] <= p['stok_minimum'] and p['stok'] > 0)
            }
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/reports/stock")
async def generate_stock_report(filter: ReportFilter):
    try:
        products = products_handler.read()
        
        # Apply filters
        if filter.kategori and filter.kategori != 'semua':
            products = [p for p in products if p['kategori'] == filter.kategori]
        
        return JSONResponse(content={
            "success": True,
            "data": products,
            "summary": {
                "total_products": len(products),
                "total_stock": sum(p['stok'] for p in products),
                "total_investment": sum(p['harga_beli'] * p['stok'] for p in products),
                "total_value": sum(p['harga_jual'] * p['stok'] for p in products),
                "potential_profit": sum((p['harga_jual'] - p['harga_beli']) * p['stok'] for p in products)
            }
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/reports/export/pdf")
async def export_report_pdf(filter: ReportFilter, background_tasks: BackgroundTasks):
    try:
        # Generate PDF report
        if filter.report_type == 'transaction':
            transactions = transactions_handler.read()
            
            # Apply filters
            if filter.start_date:
                start = datetime.fromisoformat(filter.start_date + "T00:00:00")
                transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) >= start]
            
            if filter.end_date:
                end = datetime.fromisoformat(filter.end_date + "T23:59:59")
                transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) <= end]
            
            pdf_path = pdf_generator.generate_transaction_report(transactions, filter)
            
        elif filter.report_type == 'stock':
            products = products_handler.read()
            
            if filter.kategori and filter.kategori != 'semua':
                products = [p for p in products if p['kategori'] == filter.kategori]
            
            pdf_path = pdf_generator.generate_stock_report(products)
        
        else:
            raise HTTPException(status_code=400, detail="Unsupported report type")
        
        filename = os.path.basename(pdf_path)
        
        return JSONResponse(content={
            "success": True,
            "file_url": f"/api/reports/download/{filename}",
            "filename": filename
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/reports/export/excel")
async def export_report_excel(filter: ReportFilter):
    try:
        # Generate Excel report
        if filter.report_type == 'transaction':
            transactions = transactions_handler.read()
            
            # Apply filters
            if filter.start_date:
                start = datetime.fromisoformat(filter.start_date + "T00:00:00")
                transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) >= start]
            
            if filter.end_date:
                end = datetime.fromisoformat(filter.end_date + "T23:59:59")
                transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) <= end]
            
            excel_path = excel_generator.generate_transaction_report(transactions, filter)
            
        elif filter.report_type == 'stock':
            products = products_handler.read()
            
            if filter.kategori and filter.kategori != 'semua':
                products = [p for p in products if p['kategori'] == filter.kategori]
            
            excel_path = excel_generator.generate_stock_report(products)
        
        else:
            raise HTTPException(status_code=400, detail="Unsupported report type")
        
        filename = os.path.basename(excel_path)
        
        return JSONResponse(content={
            "success": True,
            "file_url": f"/api/reports/download/{filename}",
            "filename": filename
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Telegram integration endpoints
@app.post("/api/telegram/send-receipt")
async def send_receipt_to_telegram(data: dict, background_tasks: BackgroundTasks):
    try:
        transaction_id = data.get('transaction_id')
        transactions = transactions_handler.read()
        transaction = next((t for t in transactions if t['transaction_id'] == transaction_id), None)
        
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaction not found")
        
        # Generate receipt
        pdf_path = pdf_generator.generate_receipt(transaction)
        
        # Send to Telegram
        caption = f" Struk Transaksi\nID: {transaction_id}\nTotal: Rp {transaction['total_amount']:,.0f}"
        result = telegram_bot.send_document(pdf_path, caption)
        
        if result:
            return JSONResponse(content={"success": True, "message": "Receipt sent to Telegram"})
        else:
            return JSONResponse(content={"success": False, "message": "Failed to send to Telegram"})
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/telegram/send-report")
async def send_report_to_telegram(data: dict):
    try:
        report_url = data.get('report_url')
        report_type = data.get('report_type')
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        # Get file path from URL
        filename = report_url.split('/')[-1]
        file_path = pdf_generator.reports_dir / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Report file not found")
        
        # Send to Telegram
        caption = f" Laporan {report_type}\nPeriode: {start_date} - {end_date}"
        result = telegram_bot.send_document(file_path, caption)
        
        if result:
            return JSONResponse(content={"success": True, "message": "Report sent to Telegram"})
        else:
            return JSONResponse(content={"success": False, "message": "Failed to send to Telegram"})
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Product export/import endpoints
@app.get("/api/products/export")
async def export_products():
    try:
        products = products_handler.read()
        excel_path = excel_generator.generate_stock_report(products)
        filename = os.path.basename(excel_path)
        
        return JSONResponse(content={
            "success": True,
            "excel_url": f"/api/reports/download/{filename}",
            "filename": filename
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Restock endpoints
@app.post("/api/restock")
async def create_restock(restock: RestockCreate, background_tasks: BackgroundTasks):
    try:
        products = products_handler.read()
        product_found = False
        
        for product in products:
            if product.get('id') == restock.product_id:
                # Update stock
                product['stok'] = product.get('stok', 0) + restock.quantity
                product['updated_at'] = datetime.now().isoformat()
                product_found = True
                
                # Create restock record
                restock_record = {
                    "id": str(uuid.uuid4()),
                    "product_id": restock.product_id,
                    "product_name": product.get('nama'),
                    "quantity": restock.quantity,
                    "old_stock": product.get('stok', 0) - restock.quantity,
                    "new_stock": product.get('stok', 0),
                    "note": restock.note,
                    "created_at": datetime.now().isoformat()
                }
                
                restock_handler.append(restock_record)
                products_handler.write(products)
                
                # Send Telegram notification
                background_tasks.add_task(
                    telegram_bot.send_notification,
                    f"📦 Restok Produk\n"
                    f"Produk: {product.get('nama')}\n"
                    f"Jumlah: +{restock.quantity}\n"
                    f"Stok Sekarang: {product.get('stok')}\n"
                    f"Catatan: {restock.note or '-'}"
                )
                
                return JSONResponse(
                    status_code=201,
                    content={
                        "message": "Restok berhasil",
                        "restock": restock_record,
                        "product": product
                    }
                )
        
        if not product_found:
            raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/restock-history")
async def get_restock_history(product_id: Optional[str] = None):
    try:
        history = restock_handler.read()
        
        if product_id:
            history = [h for h in history if h.get('product_id') == product_id]
        
        return JSONResponse(content={"history": history})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Dashboard data
@app.get("/api/dashboard")
async def get_dashboard_data():
    try:
        products = products_handler.read()
        transactions = transactions_handler.read()
        
        # Today's date
        today = date.today().isoformat()
        
        # Filter today's transactions
        today_transactions = [
            t for t in transactions 
            if t.get('created_at', '').startswith(today)
        ]
        
        # Calculate metrics
        today_income = sum(t.get('total_amount', 0) for t in today_transactions)
        total_transactions = len(transactions)
        total_products = len(products)
        
        # Low stock products
        low_stock = [
            p for p in products 
            if p.get('stok', 0) <= p.get('stok_minimum', 5)
        ]
        
        # Last 7 days revenue
        seven_days_ago = date.today().replace(day=date.today().day - 7)
        daily_revenue = {}
        
        for i in range(7):
            day = date.today().replace(day=date.today().day - i)
            day_str = day.isoformat()
            day_transactions = [
                t for t in transactions 
                if t.get('created_at', '').startswith(day_str)
            ]
            daily_revenue[day_str] = sum(t.get('total_amount', 0) for t in day_transactions)
        
        # Recent transactions (last 5)
        recent_transactions = sorted(
            transactions, 
            key=lambda x: x.get('created_at', ''), 
            reverse=True
        )[:5]
        
        return JSONResponse(content={
            "today_income": today_income,
            "total_transactions": total_transactions,
            "total_products": total_products,
            "low_stock_count": len(low_stock),
            "low_stock_products": low_stock,
            "daily_revenue": daily_revenue,
            "recent_transactions": recent_transactions
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Report generation
@app.post("/api/reports/generate")
async def generate_report(filter: ReportFilter, background_tasks: BackgroundTasks):
    try:
        # Get transactions based on filter
        transactions = transactions_handler.read()
        
        if filter.start_date:
            start_date = datetime.fromisoformat(filter.start_date.replace('Z', '+00:00'))
            transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) >= start_date]
        
        if filter.end_date:
            end_date = datetime.fromisoformat(filter.end_date.replace('Z', '+00:00'))
            transactions = [t for t in transactions if datetime.fromisoformat(t['created_at'].replace('Z', '+00:00')) <= end_date]
        
        if filter.kategori:
            # Filter products by category first, then get transactions containing those products
            products = products_handler.read()
            category_product_ids = [
                p['id'] for p in products 
                if p.get('kategori') == filter.kategori
            ]
            
            filtered_transactions = []
            for transaction in transactions:
                transaction_items = transaction.get('items', [])
                for item in transaction_items:
                    if item.get('product_id') in category_product_ids:
                        filtered_transactions.append(transaction)
                        break
            
            transactions = filtered_transactions
        
        # Generate PDF report
        pdf_path = pdf_generator.generate_transaction_report(transactions, filter)
        
        # Generate Excel report
        excel_path = excel_generator.generate_transaction_report(transactions, filter)
        
        # Send to Telegram
        background_tasks.add_task(
            telegram_bot.send_document,
            pdf_path,
            f"📊 Laporan Transaksi\n"
            f"Periode: {filter.start_date or 'Semua'} - {filter.end_date or 'Sekarang'}\n"
            f"Total Transaksi: {len(transactions)}"
        )
        
        return JSONResponse(content={
            "message": "Laporan berhasil digenerate",
            "pdf_url": f"/api/reports/download/{os.path.basename(pdf_path)}",
            "excel_url": f"/api/reports/download/{os.path.basename(excel_path)}"
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/reports/download/{filename}")
async def download_report(filename: str):
    file_path = BASE_DIR / "reports" / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File tidak ditemukan")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type='application/octet-stream'
    )

# Receipt generation
@app.get("/api/receipt/{transaction_id}")
async def generate_receipt(transaction_id: str, background_tasks: BackgroundTasks):
    try:
        transactions = transactions_handler.read()
        transaction = next(
            (t for t in transactions if t.get('transaction_id') == transaction_id),
            None
        )
        
        if not transaction:
            raise HTTPException(status_code=404, detail="Transaksi tidak ditemukan")
        
        # Generate receipt image
        receipt_path = pdf_generator.generate_receipt(transaction)
        
        # Send to Telegram
        background_tasks.add_task(
            telegram_bot.send_document,
            receipt_path,
            f"🧾 Struk Transaksi\n"
            f"ID: {transaction_id}\n"
            f"Total: Rp {transaction.get('total_amount', 0):,.0f}"
        )
        
        return JSONResponse(content={
            "message": "Struk berhasil digenerate",
            "receipt_url": f"/api/reports/download/{os.path.basename(receipt_path)}"
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
        access_log=True
    )
