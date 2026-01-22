import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

class ExcelGenerator:
    def __init__(self):
        self.reports_dir = Path(__file__).parent.parent / "reports"
        self.reports_dir.mkdir(exist_ok=True)
    
    def generate_transaction_report(self, transactions: List[Dict], filter_data: Dict) -> Path:
        """Generate Excel report for transactions"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"laporan_transaksi_{timestamp}.xlsx"
        filepath = self.reports_dir / filename
        
        # Create DataFrame from transactions
        data = []
        for transaction in transactions:
            date_obj = datetime.fromisoformat(transaction['created_at'].replace('Z', '+00:00'))
            for item in transaction['items']:
                data.append({
                    'Tanggal': date_obj,
                    'ID Transaksi': transaction['transaction_id'],
                    'Nama Barang': item['nama'],
                    'Kuantitas': item['quantity'],
                    'Harga Satuan': item['harga'],
                    'Subtotal': item['subtotal'],
                    'Total Transaksi': transaction['total_amount'],
                    'Metode Pembayaran': transaction['payment_method'],
                    'Dibayar': transaction['amount_paid'],
                    'Kembalian': transaction['change']
                })
        
        df = pd.DataFrame(data)
        
        # Create Excel writer with openpyxl engine
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            # Write main transaction data
            if not df.empty:
                df.to_excel(writer, sheet_name='Transaksi', index=False)
            else:
                # Create empty sheet
                pd.DataFrame().to_excel(writer, sheet_name='Transaksi', index=False)
            
            # Get workbook and worksheet for styling
            workbook = writer.book
            worksheet = writer.sheets['Transaksi']
            
            # Apply styling
            self._style_worksheet(worksheet, df)
            
            # Create summary sheet
            self._create_summary_sheet(workbook, transactions, filter_data)
            
            # Create daily summary sheet
            self._create_daily_summary_sheet(workbook, df)
        
        return filepath
    
    def _style_worksheet(self, worksheet, df):
        """Apply styling to worksheet"""
        # Define styles
        header_fill = PatternFill(start_color='4361ee', end_color='4361ee', fill_type='solid')
        header_font = Font(color='FFFFFF', bold=True)
        currency_format = '#,##0'
        
        # Style header row
        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # Auto-adjust column widths
        for column in worksheet.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            adjusted_width = min(max_length + 2, 30)
            worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Format currency columns
        currency_columns = ['Harga Satuan', 'Subtotal', 'Total Transaksi', 'Dibayar', 'Kembalian']
        for idx, col in enumerate(df.columns):
            if col in currency_columns:
                col_letter = get_column_letter(idx + 1)
                for row in range(2, len(df) + 2):
                    cell = worksheet[f'{col_letter}{row}']
                    cell.number_format = currency_format
        
        # Add borders
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        for row in worksheet.iter_rows(min_row=1, max_row=len(df)+1, max_col=len(df.columns)):
            for cell in row:
                cell.border = thin_border
    
    def _create_summary_sheet(self, workbook, transactions: List[Dict], filter_data: Dict):
        """Create summary sheet"""
        if 'Ringkasan' in workbook.sheetnames:
            workbook.remove(workbook['Ringkasan'])
        
        summary_sheet = workbook.create_sheet('Ringkasan')
        
        # Summary data
        total_transactions = len(transactions)
        total_income = sum(t['total_amount'] for t in transactions)
        avg_transaction = total_income / total_transactions if total_transactions > 0 else 0
        
        payment_methods = {}
        for transaction in transactions:
            method = transaction['payment_method']
            payment_methods[method] = payment_methods.get(method, 0) + 1
        
        # Write summary data
        summary_sheet['A1'] = 'LAPORAN RINGKASAN TRANSAKSI'
        summary_sheet['A1'].font = Font(size=14, bold=True)
        
        # Filter info
        summary_sheet['A3'] = 'FILTER:'
        summary_sheet['A3'].font = Font(bold=True)
        summary_sheet['A4'] = f"Periode: {filter_data.get('start_date', 'Semua')} - {filter_data.get('end_date', 'Sekarang')}"
        summary_sheet['A5'] = f"Kategori: {filter_data.get('kategori', 'Semua')}"
        summary_sheet['A6'] = f"Tanggal Generate: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
        
        # Statistics
        summary_sheet['A8'] = 'STATISTIK:'
        summary_sheet['A8'].font = Font(bold=True)
        summary_sheet['A9'] = f"Total Transaksi: {total_transactions}"
        summary_sheet['A10'] = f"Total Pendapatan: Rp {total_income:,.0f}"
        summary_sheet['A11'] = f"Rata-rata per Transaksi: Rp {avg_transaction:,.0f}"
        
        # Payment methods
        summary_sheet['A13'] = 'METODE PEMBAYARAN:'
        summary_sheet['A13'].font = Font(bold=True)
        
        row = 14
        for method, count in payment_methods.items():
            percentage = (count / total_transactions * 100) if total_transactions > 0 else 0
            summary_sheet[f'A{row}'] = f"{method}: {count} transaksi ({percentage:.1f}%)"
            row += 1
        
        # Auto-adjust column width
        summary_sheet.column_dimensions['A'].width = 40
    
    def _create_daily_summary_sheet(self, workbook, df):
        """Create daily summary sheet"""
        if 'Harian' in workbook.sheetnames:
            workbook.remove(workbook['Harian'])
        
        if df.empty:
            return
        
        daily_sheet = workbook.create_sheet('Harian')
        
        # Group by date
        df['Tanggal'] = pd.to_datetime(df['Tanggal']).dt.date
        daily_summary = df.groupby('Tanggal').agg({
            'ID Transaksi': 'nunique',
            'Total Transaksi': 'sum'
        }).reset_index()
        
        daily_summary.columns = ['Tanggal', 'Jumlah Transaksi', 'Total Pendapatan']
        
        # Write header
        daily_sheet['A1'] = 'Tanggal'
        daily_sheet['B1'] = 'Jumlah Transaksi'
        daily_sheet['C1'] = 'Total Pendapatan'
        
        # Apply header styling
        header_fill = PatternFill(start_color='4361ee', end_color='4361ee', fill_type='solid')
        header_font = Font(color='FFFFFF', bold=True)
        
        for cell in ['A1', 'B1', 'C1']:
            daily_sheet[cell].fill = header_fill
            daily_sheet[cell].font = header_font
            daily_sheet[cell].alignment = Alignment(horizontal='center')
        
        # Write data
        for idx, row in daily_summary.iterrows():
            daily_sheet[f'A{idx+2}'] = row['Tanggal']
            daily_sheet[f'B{idx+2}'] = row['Jumlah Transaksi']
            daily_sheet[f'C{idx+2}'] = row['Total Pendapatan']
        
        # Format currency
        for row in range(2, len(daily_summary) + 2):
            daily_sheet[f'C{row}'].number_format = '#,##0'
        
        # Auto-adjust column widths
        for col in ['A', 'B', 'C']:
            max_length = 0
            for row in range(1, len(daily_summary) + 2):
                cell_value = daily_sheet[f'{col}{row}'].value
                if cell_value:
                    max_length = max(max_length, len(str(cell_value)))
            daily_sheet.column_dimensions[col].width = max_length + 2
        
        # Add borders
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        for row in daily_sheet.iter_rows(min_row=1, max_row=len(daily_summary)+1, max_col=3):
            for cell in row:
                cell.border = thin_border
    
    def generate_stock_report(self, products: List[Dict]) -> Path:
        """Generate Excel stock report"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"laporan_stok_{timestamp}.xlsx"
        filepath = self.reports_dir / filename
        
        # Create DataFrame
        data = []
        for product in products:
            data.append({
                'ID': product['id'],
                'Nama Barang': product['nama'],
                'Kategori': product['kategori'],
                'Stok': product['stok'],
                'Stok Minimum': product['stok_minimum'],
                'Status': 'AMAN' if product['stok'] > product['stok_minimum'] else 'MENIPIS' if product['stok'] > 0 else 'HABIS',
                'Harga Beli': product['harga_beli'],
                'Harga Jual': product['harga_jual'],
                'Markup': product['harga_jual'] - product['harga_beli'],
                'Total Nilai Beli': product['harga_beli'] * product['stok'],
                'Total Nilai Jual': product['harga_jual'] * product['stok'],
                'Updated': product.get('updated_at', '')
            })
        
        df = pd.DataFrame(data)
        
        # Create Excel file
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Stok', index=False)
            
            # Get workbook for styling
            workbook = writer.book
            worksheet = writer.sheets['Stok']
            
            # Style the worksheet
            self._style_stock_worksheet(worksheet, df)
            
            # Create summary sheet
            self._create_stock_summary_sheet(workbook, products)
        
        return filepath
    
    def _style_stock_worksheet(self, worksheet, df):
        """Apply styling to stock worksheet"""
        # Header styling
        header_fill = PatternFill(start_color='4361ee', end_color='4361ee', fill_type='solid')
        header_font = Font(color='FFFFFF', bold=True)
        
        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
        
        # Auto-adjust column widths
        for column in worksheet.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)
            
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            
            adjusted_width = min(max_length + 2, 30)
            worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Format currency columns
        currency_columns = ['Harga Beli', 'Harga Jual', 'Markup', 'Total Nilai Beli', 'Total Nilai Jual']
        for idx, col in enumerate(df.columns):
            if col in currency_columns:
                col_letter = get_column_letter(idx + 1)
                for row in range(2, len(df) + 2):
                    cell = worksheet[f'{col_letter}{row}']
                    cell.number_format = '#,##0'
        
        # Color status cells
        for row in range(2, len(df) + 2):
            status_cell = worksheet[f'F{row}']
            status = status_cell.value
            
            if status == 'HABIS':
                status_cell.fill = PatternFill(start_color='FF0000', end_color='FF0000', fill_type='solid')
                status_cell.font = Font(color='FFFFFF', bold=True)
            elif status == 'MENIPIS':
                status_cell.fill = PatternFill(start_color='FFFF00', end_color='FFFF00', fill_type='solid')
                status_cell.font = Font(color='000000', bold=True)
        
        # Add borders
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        for row in worksheet.iter_rows(min_row=1, max_row=len(df)+1, max_col=len(df.columns)):
            for cell in row:
                cell.border = thin_border
    
    def _create_stock_summary_sheet(self, workbook, products: List[Dict]):
        """Create stock summary sheet"""
        if 'Ringkasan Stok' in workbook.sheetnames:
            workbook.remove(workbook['Ringkasan Stok'])
        
        summary_sheet = workbook.create_sheet('Ringkasan Stok')
        
        # Calculate totals
        total_products = len(products)
        total_stock = sum(p['stok'] for p in products)
        low_stock = sum(1 for p in products if p['stok'] <= p['stok_minimum'] and p['stok'] > 0)
        out_of_stock = sum(1 for p in products if p['stok'] == 0)
        
        total_investment = sum(p['harga_beli'] * p['stok'] for p in products)
        total_value = sum(p['harga_jual'] * p['stok'] for p in products)
        potential_profit = total_value - total_investment
        
        # Write summary
        summary_sheet['A1'] = 'RINGKASAN STOK BARANG'
        summary_sheet['A1'].font = Font(size=14, bold=True)
        
        summary_data = [
            ('Total Produk', total_products),
            ('Total Stok', total_stock),
            ('Stok Menipis', low_stock),
            ('Stok Habis', out_of_stock),
            ('Total Investasi', f"Rp {total_investment:,.0f}"),
            ('Total Nilai Jual', f"Rp {total_value:,.0f}"),
            ('Potensi Keuntungan', f"Rp {potential_profit:,.0f}"),
            ('Rata-rata Markup', f"Rp {potential_profit/total_products:,.0f}" if total_products > 0 else "Rp 0")
        ]
        
        row = 3
        for label, value in summary_data:
            summary_sheet[f'A{row}'] = label
            summary_sheet[f'A{row}'].font = Font(bold=True)
            summary_sheet[f'B{row}'] = value
            row += 1
        
        # Category summary
        row += 2
        summary_sheet[f'A{row}'] = 'RINGKASAN PER KATEGORI'
        summary_sheet[f'A{row}'].font = Font(bold=True)
        
        row += 1
        summary_sheet[f'A{row}'] = 'Kategori'
        summary_sheet[f'B{row}'] = 'Jumlah Produk'
        summary_sheet[f'C{row}'] = 'Total Stok'
        summary_sheet[f'D{row}'] = 'Nilai Investasi'
        
        # Header styling
        header_fill = PatternFill(start_color='4361ee', end_color='4361ee', fill_type='solid')
        header_font = Font(color='FFFFFF', bold=True)
        
        for col in ['A', 'B', 'C', 'D']:
            summary_sheet[f'{col}{row}'].fill = header_fill
            summary_sheet[f'{col}{row}'].font = header_font
            summary_sheet[f'{col}{row}'].alignment = Alignment(horizontal='center')
        
        # Group by category
        categories = {}
        for product in products:
            cat = product['kategori']
            if cat not in categories:
                categories[cat] = {
                    'count': 0,
                    'stock': 0,
                    'investment': 0
                }
            categories[cat]['count'] += 1
            categories[cat]['stock'] += product['stok']
            categories[cat]['investment'] += product['harga_beli'] * product['stok']
        
        row += 1
        for category, stats in categories.items():
            summary_sheet[f'A{row}'] = category
            summary_sheet[f'B{row}'] = stats['count']
            summary_sheet[f'C{row}'] = stats['stock']
            summary_sheet[f'D{row}'] = f"Rp {stats['investment']:,.0f}"
            row += 1
        
        # Auto-adjust column widths
        for col in ['A', 'B', 'C', 'D']:
            max_length = 0
            for r in range(1, row + 1):
                cell_value = summary_sheet[f'{col}{r}'].value
                if cell_value:
                    max_length = max(max_length, len(str(cell_value)))
            summary_sheet.column_dimensions[col].width = max_length + 2
