import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
from reportlab.lib.pagesizes import A4, mm, inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import arabic_reshaper
from bidi.algorithm import get_display

# Try to register Arabic font for RTL support, fallback to default
try:
    pdfmetrics.registerFont(TTFont('Arial', 'arial.ttf'))
except:
    pass

class PDFGenerator:
    def __init__(self):
        self.reports_dir = Path(__file__).parent.parent / "reports"
        self.reports_dir.mkdir(exist_ok=True)
    
    def generate_transaction_report(self, transactions: List[Dict], filter_data: Dict) -> Path:
        """Generate PDF report for transactions"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"laporan_transaksi_{timestamp}.pdf"
        filepath = self.reports_dir / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=1*cm,
            leftMargin=1*cm,
            topMargin=1*cm,
            bottomMargin=1*cm
        )
        
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            spaceAfter=20,
            alignment=1  # Center
        )
        story.append(Paragraph("LAPORAN TRANSAKSI", title_style))
        
        # Report info
        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=10,
            spaceAfter=5
        )
        
        start_date = filter_data.get('start_date', 'Semua')
        end_date = filter_data.get('end_date', 'Sekarang')
        kategori = filter_data.get('kategori', 'Semua Kategori')
        
        info_text = f"""
        <b>Periode:</b> {start_date} - {end_date}<br/>
        <b>Kategori:</b> {kategori}<br/>
        <b>Jumlah Transaksi:</b> {len(transactions)}<br/>
        <b>Tanggal Generate:</b> {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
        """
        
        story.append(Paragraph(info_text, info_style))
        story.append(Spacer(1, 20))
        
        if transactions:
            # Prepare table data
            table_data = [
                ['No', 'Tanggal', 'ID Transaksi', 'Items', 'Total', 'Pembayaran']
            ]
            
            total_income = 0
            for i, transaction in enumerate(transactions, 1):
                date_obj = datetime.fromisoformat(transaction['created_at'].replace('Z', '+00:00'))
                date_str = date_obj.strftime('%d/%m/%Y %H:%M')
                
                table_data.append([
                    str(i),
                    date_str,
                    transaction['transaction_id'],
                    str(len(transaction['items'])),
                    f"Rp {transaction['total_amount']:,.0f}",
                    transaction['payment_method']
                ])
                total_income += transaction['total_amount']
            
            # Create table
            col_widths = [1*cm, 3*cm, 4*cm, 2*cm, 4*cm, 3*cm]
            table = Table(table_data, colWidths=col_widths)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4361ee')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ALIGN', (0, 1), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
            ]))
            
            story.append(table)
            story.append(Spacer(1, 30))
            
            # Summary
            summary_style = ParagraphStyle(
                'SummaryStyle',
                parent=styles['Normal'],
                fontSize=11,
                spaceAfter=5
            )
            
            avg_transaction = total_income / len(transactions) if transactions else 0
            
            summary_text = f"""
            <b>RINGKASAN:</b><br/>
            Total Pendapatan: <b>Rp {total_income:,.0f}</b><br/>
            Rata-rata per Transaksi: <b>Rp {avg_transaction:,.0f}</b><br/>
            Total Transaksi: <b>{len(transactions)}</b>
            """
            
            story.append(Paragraph(summary_text, summary_style))
        else:
            story.append(Paragraph("Tidak ada transaksi ditemukan dalam periode ini.", styles['Normal']))
        
        # Build PDF
        doc.build(story)
        return filepath
    
    def generate_receipt(self, transaction: Dict, paper_size: str = '58mm') -> Path:
        """Generate thermal receipt"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"struk_{transaction['transaction_id']}_{timestamp}.pdf"
        filepath = self.reports_dir / filename
        
        # Paper sizes
        sizes = {
            '58mm': (58*mm, 297*mm),  # Thermal 58mm width
            '80mm': (80*mm, 297*mm)   # Thermal 80mm width
        }
        
        width, height = sizes.get(paper_size, sizes['58mm'])
        
        # Create canvas
        c = canvas.Canvas(str(filepath), pagesize=(width, height))
        
        # Set margins
        margin_left = 3*mm
        margin_right = 3*mm
        y_position = height - 10*mm
        
        # Company header
        c.setFont("Helvetica-Bold", 10)
        c.drawCentredString(width/2, y_position, "TOKO RETAIL")
        y_position -= 5*mm
        
        c.setFont("Helvetica", 8)
        c.drawCentredString(width/2, y_position, "Jl. Contoh No. 123, Jakarta")
        y_position -= 4*mm
        c.drawCentredString(width/2, y_position, "Telp: (021) 123-4567")
        y_position -= 6*mm
        
        # Separator line
        c.line(margin_left, y_position, width - margin_right, y_position)
        y_position -= 8*mm
        
        # Transaction info
        c.setFont("Helvetica", 8)
        c.drawString(margin_left, y_position, f"ID: {transaction['transaction_id']}")
        y_position -= 4*mm
        
        date_obj = datetime.fromisoformat(transaction['created_at'].replace('Z', '+00:00'))
        date_str = date_obj.strftime('%d/%m/%Y %H:%M:%S')
        c.drawString(margin_left, y_position, f"Tanggal: {date_str}")
        y_position -= 6*mm
        
        # Items header
        c.setFont("Helvetica-Bold", 8)
        c.drawString(margin_left, y_position, "ITEM")
        c.drawString(width - margin_right - 25*mm, y_position, "QTY")
        c.drawString(width - margin_right - 15*mm, y_position, "HARGA")
        c.drawString(width - margin_right, y_position, "SUB")
        y_position -= 4*mm
        
        c.line(margin_left, y_position, width - margin_right, y_position)
        y_position -= 4*mm
        
        # Items
        c.setFont("Helvetica", 8)
        for item in transaction['items']:
            # Product name (truncate if too long)
            product_name = item['nama']
            if len(product_name) > 20:
                product_name = product_name[:17] + "..."
            
            # Wrap text if needed
            lines = []
            if len(product_name) > 20:
                words = product_name.split()
                line = ""
                for word in words:
                    if len(line + word) <= 20:
                        line += word + " "
                    else:
                        lines.append(line.strip())
                        line = word + " "
                if line:
                    lines.append(line.strip())
            else:
                lines = [product_name]
            
            # Draw first line with quantity and price
            c.drawString(margin_left, y_position, lines[0])
            c.drawRightString(width - margin_right - 25*mm, y_position, str(item['quantity']))
            c.drawRightString(width - margin_right - 15*mm, y_position, f"{item['harga']:,.0f}")
            c.drawRightString(width - margin_right, y_position, f"{item['subtotal']:,.0f}")
            y_position -= 4*mm
            
            # Draw remaining lines
            for line in lines[1:]:
                c.drawString(margin_left, y_position, line)
                y_position -= 4*mm
            
            y_position -= 2*mm
        
        # Separator
        y_position -= 2*mm
        c.line(margin_left, y_position, width - margin_right, y_position)
        y_position -= 6*mm
        
        # Totals
        c.setFont("Helvetica", 9)
        c.drawString(margin_left, y_position, "SUBTOTAL:")
        c.drawRightString(width - margin_right, y_position, f"Rp {transaction['total_amount']:,.0f}")
        y_position -= 5*mm
        
        c.drawString(margin_left, y_position, "PEMBAYARAN:")
        c.drawRightString(width - margin_right, y_position, transaction['payment_method'].upper())
        y_position -= 5*mm
        
        c.drawString(margin_left, y_position, "DIBAYAR:")
        c.drawRightString(width - margin_right, y_position, f"Rp {transaction['amount_paid']:,.0f}")
        y_position -= 5*mm
        
        c.setFont("Helvetica-Bold", 10)
        c.drawString(margin_left, y_position, "KEMBALI:")
        c.drawRightString(width - margin_right, y_position, f"Rp {transaction['change']:,.0f}")
        y_position -= 10*mm
        
        # Thank you message
        c.setFont("Helvetica-Oblique", 8)
        c.drawCentredString(width/2, y_position, "Terima kasih telah berbelanja")
        y_position -= 4*mm
        c.drawCentredString(width/2, y_position, "Barang yang sudah dibeli tidak dapat ditukar/dikembalikan")
        
        # Save PDF
        c.save()
        return filepath
    
    def generate_stock_report(self, products: List[Dict]) -> Path:
        """Generate stock report PDF"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"laporan_stok_{timestamp}.pdf"
        filepath = self.reports_dir / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=1*cm,
            leftMargin=1*cm,
            topMargin=1*cm,
            bottomMargin=1*cm
        )
        
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            spaceAfter=20,
            alignment=1
        )
        story.append(Paragraph("LAPORAN STOK BARANG", title_style))
        
        # Date info
        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=10,
            spaceAfter=20
        )
        
        info_text = f"""
        <b>Tanggal Generate:</b> {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}<br/>
        <b>Total Produk:</b> {len(products)}
        """
        
        story.append(Paragraph(info_text, info_style))
        
        if products:
            # Prepare table data
            table_data = [
                ['No', 'Nama Barang', 'Kategori', 'Stok', 'Min. Stok', 'Status', 'Harga Beli', 'Harga Jual']
            ]
            
            low_stock_count = 0
            for i, product in enumerate(products, 1):
                status = "AMAN"
                if product['stok'] <= 0:
                    status = "HABIS"
                elif product['stok'] <= product['stok_minimum']:
                    status = "MENIPIS"
                    low_stock_count += 1
                
                table_data.append([
                    str(i),
                    product['nama'],
                    product['kategori'],
                    str(product['stok']),
                    str(product['stok_minimum']),
                    status,
                    f"Rp {product['harga_beli']:,.0f}",
                    f"Rp {product['harga_jual']:,.0f}"
                ])
            
            # Create table
            col_widths = [1*cm, 4*cm, 2*cm, 2*cm, 2*cm, 2*cm, 3*cm, 3*cm]
            table = Table(table_data, colWidths=col_widths)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4361ee')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ALIGN', (0, 1), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('BACKGROUND', (5, 1), (5, -1), colors.HexColor('#ffeaa7')),  # Status column
            ]))
            
            # Color status cells
            for i, row in enumerate(table_data[1:], 1):
                status = row[5]
                if status == "HABIS":
                    table.setStyle(TableStyle([
                        ('BACKGROUND', (5, i), (5, i), colors.HexColor('#ff7675')),
                        ('TEXTCOLOR', (5, i), (5, i), colors.white),
                    ]))
                elif status == "MENIPIS":
                    table.setStyle(TableStyle([
                        ('BACKGROUND', (5, i), (5, i), colors.HexColor('#fdcb6e')),
                        ('TEXTCOLOR', (5, i), (5, i), colors.black),
                    ]))
            
            story.append(table)
            story.append(Spacer(1, 20))
            
            # Summary
            summary_style = ParagraphStyle(
                'SummaryStyle',
                parent=styles['Normal'],
                fontSize=11,
                spaceAfter=5
            )
            
            total_investment = sum(p['harga_beli'] * p['stok'] for p in products)
            total_value = sum(p['harga_jual'] * p['stok'] for p in products)
            
            summary_text = f"""
            <b>RINGKASAN STOK:</b><br/>
            Total Produk: <b>{len(products)}</b><br/>
            Stok Menipis: <b>{low_stock_count}</b><br/>
            Total Nilai Investasi: <b>Rp {total_investment:,.0f}</b><br/>
            Total Nilai Jual: <b>Rp {total_value:,.0f}</b><br/>
            Potensi Keuntungan: <b>Rp {total_value - total_investment:,.0f}</b>
            """
            
            story.append(Paragraph(summary_text, summary_style))
        
        # Build PDF
        doc.build(story)
        return filepath
