"""
Module for generating reports in PDF and Excel formats
Image processing only
"""

import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import json
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import os
from config import Config


class ReportGenerator:
    """Report generator in various formats."""
    
    def __init__(self, output_folder: str = Config.OUTPUT_FOLDER):
        """
        Initialize report generator.
        
        Args:
            output_folder: Folder for saving reports
        """
        self.output_folder = Path(output_folder)
        self.pdf_folder = self.output_folder / 'PDF'
        self.excel_folder = self.output_folder / 'Excel'
        self.images_folder = self.output_folder / 'images'
        
        # Create necessary directories
        for folder in [self.output_folder, self.pdf_folder, self.excel_folder, 
                      self.images_folder]:
            folder.mkdir(exist_ok=True)
        
        # Initialize PDF styles
        self._init_pdf_styles()
    
    def _init_pdf_styles(self):
        """Initialize styles for PDF document."""
        styles = getSampleStyleSheet()
        
        # Title
        self.title_style = ParagraphStyle(
            'Title',
            parent=styles['Title'],
            fontName='Helvetica-Bold',
            fontSize=16,
            spaceAfter=30,
            textColor=colors.HexColor('#2E86C1'),
            alignment=TA_CENTER
        )
        
        # Heading 1
        self.heading1_style = ParagraphStyle(
            'Heading1',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=14,
            spaceAfter=12,
            spaceBefore=20,
            textColor=colors.HexColor('#2E86C1'),
            alignment=TA_LEFT
        )
        
        # Normal text
        self.normal_style = ParagraphStyle(
            'Normal',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=12,
            alignment=TA_LEFT
        )
        
        # Centered text
        self.center_style = ParagraphStyle(
            'Center',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            alignment=TA_CENTER
        )
        
        # Bold text
        self.bold_style = ParagraphStyle(
            'Bold',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=10,
            alignment=TA_LEFT
        )
        
        # Timestamp
        self.timestamp_style = ParagraphStyle(
            'Timestamp',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            textColor=colors.grey,
            alignment=TA_CENTER
        )
        
        # Small text
        self.small_style = ParagraphStyle(
            'Small',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=8,
            alignment=TA_LEFT
        )
    
    def generate_excel_report(
        self,
        request_data: Dict,
        statistics: Dict,
        output_filename: Optional[str] = None
    ) -> str:
        """
        Generate report in Excel format.
        
        Args:
            request_data: Request data
            statistics: Processing statistics
            output_filename: Output filename
            
        Returns:
            Path to saved file
        """
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"elephant_report_{timestamp}.xlsx"
        
        output_path = self.excel_folder / output_filename
        
        # Create Excel writer
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # Summary sheet
            summary_data = {
                'Parameter': [
                    'Request ID',
                    'File',
                    'Upload Time',
                    'Processing Time (sec)',
                    'Unique Elephants',
                    'Status'
                ],
                'Value': [
                    request_data.get('request_id', ''),
                    request_data.get('filename', ''),
                    request_data.get('upload_time', ''),
                    request_data.get('processing_time', ''),
                    request_data.get('unique_elephants_count', 0),
                    request_data.get('status', '')
                ]
            }
            
            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(writer, sheet_name='Summary', index=False)
            
            # Statistics sheet
            if statistics:
                stats_data = []
                for key, value in statistics.items():
                    if isinstance(value, dict):
                        for sub_key, sub_value in value.items():
                            stats_data.append([f"{key}.{sub_key}", str(sub_value)])
                    else:
                        stats_data.append([key, str(value)])
                
                stats_df = pd.DataFrame(stats_data, columns=['Parameter', 'Value'])
                stats_df.to_excel(writer, sheet_name='Statistics', index=False)
            
            # Elephants details sheet
            if 'detections' in statistics and statistics['detections']:
                elephants_data = []
                for i, det in enumerate(statistics['detections'], 1):
                    elephants_data.append([
                        i,
                        det.get('hash', ''),
                        det.get('confidence', 0),
                        str(det.get('bbox', [])),
                        det.get('area', 0)
                    ])
                
                elephants_df = pd.DataFrame(
                    elephants_data,
                    columns=['No', 'Hash', 'Confidence', 'Bounding Box', 'Area']
                )
                elephants_df.to_excel(writer, sheet_name='Elephants', index=False)
            
            # Image information sheet
            image_info_data = {
                'Parameter': [
                    'File Name',
                    'Resolution',
                    'File Size',
                    'Unique Elephants'
                ],
                'Value': [
                    statistics.get('image_file', ''),
                    statistics.get('resolution', ''),
                    f"{request_data.get('file_size', 0) / 1024:.1f} KB",
                    statistics.get('unique_elephants_count', 0)
                ]
            }
            
            image_info_df = pd.DataFrame(image_info_data)
            image_info_df.to_excel(writer, sheet_name='Image', index=False)
            
            # Adjust column widths
            for sheet_name in writer.sheets:
                worksheet = writer.sheets[sheet_name]
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    worksheet.column_dimensions[column_letter].width = adjusted_width
        
        return str(output_path)
    
    def generate_pdf_report(
        self,
        request_data: Dict,
        statistics: Dict,
        output_filename: Optional[str] = None
    ) -> str:
        """
        Generate report in PDF format with English text.
        
        Args:
            request_data: Request data
            statistics: Processing statistics
            output_filename: Output filename
            
        Returns:
            Path to saved file
        """
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"elephant_report_{timestamp}.pdf"
        
        output_path = self.pdf_folder / output_filename
        
        # Create document
        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm,
            title="Elephant Detection Report",
            author="Elephant Detector"
        )
        
        # Document content
        story = []
        
        # Title
        title = Paragraph("ELEPHANT DETECTION REPORT", self.title_style)
        story.append(title)
        story.append(Spacer(1, 0.5*cm))
        
        # Request Information
        story.append(Paragraph("Request Information", self.heading1_style))
        story.append(Spacer(1, 0.2*cm))
        
        request_info = [
            ["Parameter", "Value"],
            ["Request ID", request_data.get('request_id', '')],
            ["File", request_data.get('filename', '')],
            ["Upload Time", request_data.get('upload_time', '')],
            ["Processing Time", f"{request_data.get('processing_time', 0):.2f} sec"],
            ["Unique Elephants", str(request_data.get('unique_elephants_count', 0))],
            ["Status", self._get_status_text(request_data.get('status', ''))]
        ]
        
        request_table = Table(request_info, colWidths=[5*cm, 10*cm])
        request_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2E86C1')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 1), (0, -1), 'LEFT'),
            ('ALIGN', (1, 1), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
        ]))
        
        story.append(request_table)
        story.append(Spacer(1, 0.5*cm))
        
        # Image Information
        story.append(Paragraph("Image Information", self.heading1_style))
        story.append(Spacer(1, 0.2*cm))
        
        image_info = [
            ["Parameter", "Value"],
            ["File Name", statistics.get('image_file', '')],
            ["Resolution", statistics.get('resolution', '')],
            ["File Size", f"{request_data.get('file_size', 0) / 1024:.1f} KB"],
            ["Detected Elephants", statistics.get('unique_elephants_count', 0)]
        ]
        
        image_table = Table(image_info, colWidths=[5*cm, 10*cm])
        image_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#27AE60')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 1), (0, -1), 'LEFT'),
            ('ALIGN', (1, 1), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
        ]))
        
        story.append(image_table)
        story.append(Spacer(1, 0.5*cm))
        
        # Processing Statistics
        if statistics:
            story.append(Paragraph("Processing Statistics", self.heading1_style))
            story.append(Spacer(1, 0.2*cm))
            
            stats_info = []
            for key, value in statistics.items():
                skip_keys = ['detections', 'image_file', 'resolution', 'output_image', 
                           'unique_elephants_count']
                if key not in skip_keys:
                    if isinstance(value, dict):
                        for sub_key, sub_value in value.items():
                            stats_info.append([f"{key}.{sub_key}", str(sub_value)])
                    else:
                        readable_key = self._get_readable_key(key)
                        stats_info.append([readable_key, str(value)])
            
            if stats_info:
                if len(stats_info) > 10:
                    stats_info = stats_info[:10]
                
                stats_table = Table(stats_info, colWidths=[7*cm, 8*cm])
                stats_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E74C3C')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('ALIGN', (0, 1), (0, -1), 'LEFT'),
                    ('ALIGN', (1, 1), (1, -1), 'LEFT'),
                    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
                ]))
                story.append(stats_table)
                story.append(Spacer(1, 0.5*cm))
        
        # Elephant Details
        if 'detections' in statistics and statistics['detections']:
            story.append(Paragraph("Elephant Detection Details", self.heading1_style))
            story.append(Spacer(1, 0.2*cm))
            
            elephants_data = [["No", "Hash", "Confidence", "Bounding Box", "Area"]]
            for i, det in enumerate(statistics['detections'], 1):
                elephants_data.append([
                    str(i),
                    det.get('hash', '')[:8] + '...',
                    f"{det.get('confidence', 0):.3f}",
                    f"{det.get('bbox', [])}",
                    str(det.get('area', 0))
                ])
            
            elephants_table = Table(elephants_data, colWidths=[1*cm, 3*cm, 2.5*cm, 5*cm, 2*cm])
            elephants_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#8E44AD')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                ('BACKGROUND', (0, 1), (-1, -1), colors.whitesmoke),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
            ]))
            
            story.append(elephants_table)
            story.append(Spacer(1, 0.5*cm))
            
            # Add summary
            total_detections = len(statistics['detections'])
            avg_confidence = sum(d.get('confidence', 0) for d in statistics['detections']) / total_detections if total_detections > 0 else 0
            total_area = sum(d.get('area', 0) for d in statistics['detections'])
            
            summary_text = f"""
            <b>Detection Summary:</b><br/>
            Total Detections: {total_detections}<br/>
            Average Confidence: {avg_confidence:.3f}<br/>
            Total Detection Area: {total_area} pixels
            """
            
            summary_paragraph = Paragraph(summary_text, self.normal_style)
            story.append(summary_paragraph)
            story.append(Spacer(1, 0.5*cm))
        
        # Timestamp
        story.append(Spacer(1, 1*cm))
        timestamp_text = f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        timestamp = Paragraph(timestamp_text, self.timestamp_style)
        story.append(timestamp)
        
        # Add note
        story.append(Spacer(1, 0.5*cm))
        note_text = "Note: Detection performed using YOLOv11 model"
        note_paragraph = Paragraph(note_text, self.small_style)
        story.append(note_paragraph)
        
        # Build document
        try:
            doc.build(story)
            print(f"PDF report created: {output_path}")
        except Exception as e:
            print(f"Error creating PDF report: {e}")
            self._create_fallback_pdf(request_data, statistics, output_path)
        
        return str(output_path)
    
    def _create_fallback_pdf(self, request_data: Dict, statistics: Dict, output_path: Path):
        """Creates PDF using simple method."""
        try:
            c = canvas.Canvas(str(output_path), pagesize=A4)
            width, height = A4
            
            # Title
            c.setFont("Helvetica-Bold", 16)
            c.drawString(2*cm, height - 3*cm, "ELEPHANT DETECTION REPORT")
            
            # Request Information
            c.setFont("Helvetica-Bold", 12)
            c.drawString(2*cm, height - 4.5*cm, "Request Information:")
            
            c.setFont("Helvetica", 10)
            y = height - 5.5*cm
            info_lines = [
                f"Request ID: {request_data.get('request_id', '')}",
                f"File: {request_data.get('filename', '')}",
                f"Upload Time: {request_data.get('upload_time', '')}",
                f"Processing Time: {request_data.get('processing_time', 0):.2f} sec",
                f"Unique Elephants: {request_data.get('unique_elephants_count', 0)}",
                f"Status: {self._get_status_text(request_data.get('status', ''))}"
            ]
            
            for line in info_lines:
                c.drawString(2.5*cm, y, line)
                y -= 0.7*cm
            
            # Image Information
            y -= 0.5*cm
            c.setFont("Helvetica-Bold", 12)
            c.drawString(2*cm, y, "Image Information:")
            
            c.setFont("Helvetica", 10)
            y -= 0.7*cm
            image_lines = [
                f"File Name: {statistics.get('image_file', '')}",
                f"Resolution: {statistics.get('resolution', '')}",
                f"File Size: {request_data.get('file_size', 0) / 1024:.1f} KB",
                f"Detected Elephants: {statistics.get('unique_elephants_count', 0)}"
            ]
            
            for line in image_lines:
                c.drawString(2.5*cm, y, line)
                y -= 0.7*cm
            
            # Timestamp
            y = 2*cm
            c.setFont("Helvetica", 9)
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            c.drawString(2*cm, y, f"Report Generated: {timestamp}")
            
            c.save()
            print(f"Simple PDF report created: {output_path}")
            
        except Exception as e:
            print(f"Error creating simple PDF: {e}")
    
    def _get_readable_key(self, key: str) -> str:
        """Convert key to readable format."""
        mapping = {
            'total_detections': 'Total Detections',
            'processing_time': 'Processing Time',
            'output_image': 'Output Path',
            'detections': 'Detections',
            'image_file': 'Image File',
            'resolution': 'Resolution',
            'unique_elephants_count': 'Unique Elephants'
        }
        return mapping.get(key, key.replace('_', ' ').title())
    
    def _get_status_text(self, status: str) -> str:
        """Return readable status text."""
        status_map = {
            'completed': 'Completed',
            'processing': 'Processing',
            'failed': 'Failed',
            'pending': 'Pending'
        }
        return status_map.get(status, status)
    
    def generate_comparison_report(
        self,
        requests_data: List[Dict],
        output_filename: Optional[str] = None
    ) -> str:
        """
        Generate comparison report for multiple requests.
        
        Args:
            requests_data: List of request data
            output_filename: Output filename
            
        Returns:
            Path to saved file
        """
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"comparison_report_{timestamp}.xlsx"
        
        output_path = self.excel_folder / output_filename
        
        # Prepare data for comparison
        comparison_data = []
        for req in requests_data:
            comparison_data.append({
                'Request ID': req.get('request_id', ''),
                'File': req.get('filename', ''),
                'Date': req.get('upload_time', ''),
                'Processing Time (sec)': req.get('processing_time', 0),
                'Unique Elephants': req.get('unique_elephants_count', 0),
                'Status': req.get('status', '')
            })
        
        df = pd.DataFrame(comparison_data)
        
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Comparison', index=False)
            
            # Add summary statistics
            if not df.empty:
                summary_stats = {
                    'Metric': [
                        'Total Requests',
                        'Successful Requests',
                        'Total Elephants Detected',
                        'Average Processing Time (sec)',
                        'Average Elephants per Request'
                    ],
                    'Value': [
                        len(df),
                        len(df[df['Status'] == 'completed']),
                        df['Unique Elephants'].sum(),
                        df['Processing Time (sec)'].mean(),
                        df['Unique Elephants'].mean()
                    ]
                }
                
                summary_df = pd.DataFrame(summary_stats)
                summary_df.to_excel(writer, sheet_name='Summary', index=False)
            
            # Add monthly analysis
            if len(df) >= 3:
                try:
                    df['Date'] = pd.to_datetime(df['Date'])
                    df['Month'] = df['Date'].dt.strftime('%Y-%m')
                    monthly_stats = df.groupby('Month').agg({
                        'Unique Elephants': 'sum',
                        'Processing Time (sec)': 'mean',
                        'Request ID': 'count'
                    }).rename(columns={'Request ID': 'Request Count'})
                    
                    monthly_stats.to_excel(writer, sheet_name='Monthly Statistics')
                except:
                    pass
        
        return str(output_path)
    
    def save_image(self, image_data, filename: str) -> str:
        """
        Save image to images folder.
        
        Args:
            image_data: Image data
            filename: Filename
            
        Returns:
            Path to saved file
        """
        output_path = self.images_folder / filename
        
        # If image_data is PIL Image object
        if hasattr(image_data, 'save'):
            image_data.save(output_path)
        # If image_data is file path
        elif isinstance(image_data, (str, Path)):
            import shutil
            shutil.copy2(image_data, output_path)
        # If image_data is bytes
        elif isinstance(image_data, bytes):
            with open(output_path, 'wb') as f:
                f.write(image_data)
        else:
            raise ValueError(f"Unsupported image data type: {type(image_data)}")
        
        return str(output_path)