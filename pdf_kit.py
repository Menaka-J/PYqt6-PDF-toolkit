import sys
import os
import tempfile
from pathlib import Path
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QListWidget, QLabel, 
                            QProgressBar, QMessageBox, QFileDialog, QTabWidget,
                            QSplitter, QGroupBox, QSpinBox, QCheckBox, QTextEdit,
                            QDialog, QDialogButtonBox, QLineEdit, QFrame)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QIcon, QPixmap, QFont, QPainter, QColor
import fitz  # PyMuPDF
from PyPDF2 import PdfMerger, PdfWriter, PdfReader
import img2pdf

class StyledButton(QPushButton):
    """Custom styled button with hover effects"""
    def __init__(self, text, color="#3498db", hover_color="#2980b9"):
        super().__init__(text)
        self.base_color = color
        self.hover_color = hover_color
        self.setMinimumHeight(40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_style()
        
    def enterEvent(self, event):
        self.update_style(hover=True)
        super().enterEvent(event)
        
    def leaveEvent(self, event):
        self.update_style(hover=False)
        super().leaveEvent(event)
        
    def update_style(self, hover=False):
        color = self.hover_color if hover else self.base_color
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background-color: {self.hover_color};
                transform: scale(1.02);
            }}
            QPushButton:pressed {{
                background-color: {self.darken_color(self.hover_color)};
                padding: 9px 15px 7px 17px;
            }}
            QPushButton:disabled {{
                background-color: #bdc3c7;
                color: #7f8c8d;
            }}
        """)
    
    def darken_color(self, color):
        """Darken color for pressed effect"""
        return QColor(color).darker(120).name()

class AnimatedProgressBar(QProgressBar):
    """Progress bar with smooth animation"""
    def __init__(self):
        super().__init__()
        self.animation = QPropertyAnimation(self, b"value")
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.setDuration(500)
        
    def setValue(self, value):
        self.animation.setStartValue(self.value())
        self.animation.setEndValue(value)
        self.animation.start()

class PDFWorker(QThread):
    """Background worker for PDF operations"""
    progress_updated = pyqtSignal(int)
    operation_finished = pyqtSignal(str, bool)  # message, success
    progress_message = pyqtSignal(str)

    def __init__(self, operation_type, files, output_path, options=None):
        super().__init__()
        self.operation_type = operation_type
        self.files = files
        self.output_path = output_path
        self.options = options or {}

    def run(self):
        try:
            if self.operation_type == "merge":
                self.merge_pdfs()
            elif self.operation_type == "split":
                self.split_pdf()
            elif self.operation_type == "compress":
                self.compress_pdf()
            elif self.operation_type == "images_to_pdf":
                self.images_to_pdf()
            elif self.operation_type == "add_annotation":
                self.add_annotation()
            self.operation_finished.emit(f"Operation completed successfully!\nOutput: {self.output_path}", True)
        except Exception as e:
            self.operation_finished.emit(f"Error: {str(e)}", False)

    def merge_pdfs(self):
        """Merge multiple PDF files"""
        merger = PdfMerger()
        total_files = len(self.files)
        
        for i, file_path in enumerate(self.files):
            self.progress_message.emit(f"Merging {os.path.basename(file_path)}...")
            merger.append(file_path)
            self.progress_updated.emit(int((i + 1) / total_files * 100))
        
        with open(self.output_path, 'wb') as output_file:
            merger.write(output_file)
        merger.close()

    def split_pdf(self):
        """Split PDF into individual pages"""
        with open(self.files[0], 'rb') as file:
            reader = PdfReader(file)
            total_pages = len(reader.pages)
            
            for page_num in range(total_pages):
                self.progress_message.emit(f"Splitting page {page_num + 1}...")
                writer = PdfWriter()
                writer.add_page(reader.pages[page_num])
                
                output_filename = self.output_path.replace('.pdf', f'_page_{page_num + 1}.pdf')
                with open(output_filename, 'wb') as output_file:
                    writer.write(output_file)
                
                self.progress_updated.emit(int((page_num + 1) / total_pages * 100))

    def compress_pdf(self):
        """Compress PDF file"""
        doc = fitz.open(self.files[0])
        
        # Apply compression options
        if self.options.get('compress_images', False):
            for page_num in range(len(doc)):
                self.progress_message.emit(f"Compressing page {page_num + 1}...")
                page = doc[page_num]
                pix = page.get_pixmap(matrix=fitz.Matrix(0.5, 0.5))  # Reduce resolution
                page.insert_image(page.rect, pixmap=pix)
                self.progress_updated.emit(int((page_num + 1) / len(doc) * 50))
        
        # Save with compression
        doc.save(self.output_path, garbage=4, deflate=True, clean=True)
        doc.close()

    def images_to_pdf(self):
        """Convert images to PDF"""
        with open(self.output_path, "wb") as f:
            f.write(img2pdf.convert(self.files))

    def add_annotation(self):
        """Add annotation to PDF"""
        doc = fitz.open(self.files[0])
        page = doc[0]  # Add to first page
        
        # Add a text annotation
        annot = page.add_text_annot(
            point=fitz.Point(50, 50),
            text=self.options.get('annotation_text', 'Annotation')
        )
        
        doc.save(self.output_path)
        doc.close()

class DraggableListWidget(QListWidget):
    """Custom list widget that supports drag and drop with beautiful styling"""
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DragDropMode.DropOnly)
        self.setStyleSheet("""
            QListWidget {
                background-color: #f8f9fa;
                border: 2px dashed #dee2e6;
                border-radius: 10px;
                padding: 10px;
                font-size: 12px;
                color: #6c757d;
            }
            QListWidget::item {
                background-color: white;
                border: 1px solid #e9ecef;
                border-radius: 6px;
                padding: 8px;
                margin: 2px;
            }
            QListWidget::item:hover {
                background-color: #e3f2fd;
                border: 1px solid #2196f3;
            }
            QListWidget::item:selected {
                background-color: #2196f3;
                color: white;
            }
        """)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet("""
                QListWidget {
                    background-color: #e3f2fd;
                    border: 2px dashed #2196f3;
                    border-radius: 10px;
                    padding: 10px;
                    font-size: 12px;
                    color: #2196f3;
                }
            """)

    def dragLeaveEvent(self, event):
        self.setStyleSheet("""
            QListWidget {
                background-color: #f8f9fa;
                border: 2px dashed #dee2e6;
                border-radius: 10px;
                padding: 10px;
                font-size: 12px;
                color: #6c757d;
            }
        """)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self.setStyleSheet("""
            QListWidget {
                background-color: #f8f9fa;
                border: 2px dashed #dee2e6;
                border-radius: 10px;
                padding: 10px;
                font-size: 12px;
                color: #6c757d;
            }
        """)
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if file_path.lower().endswith(('.pdf', '.png', '.jpg', '.jpeg')):
                self.addItem(file_path)
        event.acceptProposedAction()

class AnnotationDialog(QDialog):
    """Dialog for adding annotations with modern styling"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Annotation")
        self.setModal(True)
        self.resize(500, 300)
        self.setStyleSheet("""
            QDialog {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                    stop: 0 #667eea, stop: 1 #764ba2);
            }
            QWidget {
                background: white;
                border-radius: 10px;
                margin: 10px;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Header
        header = QLabel("Add Annotation")
        header.setStyleSheet("""
            QLabel {
                font-size: 18px;
                font-weight: bold;
                color: #2c3e50;
                padding: 10px;
                background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #667eea, stop: 1 #764ba2);
                border-radius: 8px;
                color: white;
                margin-bottom: 10px;
            }
        """)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        # Annotation text
        layout.addWidget(QLabel("Annotation Text:"))
        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("Enter your annotation text here...")
        self.text_edit.setStyleSheet("""
            QTextEdit {
                border: 2px solid #bdc3c7;
                border-radius: 8px;
                padding: 10px;
                font-size: 12px;
                background-color: #f8f9fa;
                min-height: 100px;
            }
            QTextEdit:focus {
                border-color: #3498db;
                background-color: white;
            }
        """)
        layout.addWidget(self.text_edit)
        
        # Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | 
                                    QDialogButtonBox.StandardButton.Cancel)
        button_box.setStyleSheet("""
            QDialogButtonBox {
                background: transparent;
            }
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QPushButton:pressed {
                background-color: #21618c;
            }
            QPushButton#cancelButton {
                background-color: #e74c3c;
            }
            QPushButton#cancelButton:hover {
                background-color: #c0392b;
            }
        """)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        self.setLayout(layout)
    
    def get_annotation_text(self):
        return self.text_edit.toPlainText()

class PDFToolkit(QMainWindow):
    def __init__(self):
        super().__init__()
        self.files = []
        self.init_ui()
        self.apply_styles()
        
    def init_ui(self):
        self.setWindowTitle("PDF Toolkit Pro - Merge, Split, Compress & Annotate")
        self.setGeometry(100, 100, 1000, 800)
        
        # Set window icon and properties
        self.setMinimumSize(900, 700)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        central_widget.setLayout(layout)
        
        # Header
        header = QLabel("📄 PDF Toolkit Pro")
        header.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
                color: #2c3e50;
                padding: 15px;
                background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #667eea, stop: 1 #764ba2);
                border-radius: 15px;
                color: white;
                margin-bottom: 10px;
            }
        """)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        # Subtitle
        subtitle = QLabel("Professional PDF Manipulation Tool")
        subtitle.setStyleSheet("""
            QLabel {
                font-size: 14px;
                color: #7f8c8d;
                padding: 5px;
                text-align: center;
                margin-bottom: 10px;
            }
        """)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        
        # Create tabs
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 2px solid #dee2e6;
                border-radius: 10px;
                background-color: white;
            }
            QTabWidget::tab-bar {
                alignment: center;
            }
            QTabBar::tab {
                background-color: #f8f9fa;
                border: 1px solid #dee2e6;
                border-bottom: none;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
                padding: 12px 20px;
                margin-right: 2px;
                font-weight: bold;
                color: #6c757d;
            }
            QTabBar::tab:selected {
                background-color: white;
                border-color: #dee2e6;
                border-bottom: 2px solid #3498db;
                color: #3498db;
            }
            QTabBar::tab:hover {
                background-color: #e9ecef;
                color: #495057;
            }
        """)
        layout.addWidget(self.tabs)
        
        # Create tabs
        merge_tab = self.create_merge_tab()
        split_tab = self.create_split_tab()
        compress_tab = self.create_compress_tab()
        images_tab = self.create_images_tab()
        annotate_tab = self.create_annotate_tab()
        
        self.tabs.addTab(merge_tab, "🔄 Merge PDFs")
        self.tabs.addTab(split_tab, "✂️ Split PDF")
        self.tabs.addTab(compress_tab, "🗜️ Compress PDF")
        self.tabs.addTab(images_tab, "🖼️ Images to PDF")
        self.tabs.addTab(annotate_tab, "📝 Annotate PDF")
        
        # Progress section
        progress_group = QGroupBox("Operation Progress")
        progress_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                color: #2c3e50;
                border: 2px solid #bdc3c7;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 8px 0 8px;
            }
        """)
        progress_layout = QVBoxLayout()
        
        self.progress_label = QLabel("Ready to process your PDF files...")
        self.progress_label.setStyleSheet("""
            QLabel {
                font-size: 12px;
                color: #7f8c8d;
                padding: 5px;
            }
        """)
        
        self.progress_bar = AnimatedProgressBar()
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 2px solid #bdc3c7;
                border-radius: 8px;
                text-align: center;
                background-color: #ecf0f1;
                height: 20px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #667eea, stop: 1 #764ba2);
                border-radius: 6px;
            }
        """)
        self.progress_bar.setVisible(False)
        
        progress_layout.addWidget(self.progress_label)
        progress_layout.addWidget(self.progress_bar)
        progress_group.setLayout(progress_layout)
        layout.addWidget(progress_group)
        
    def apply_styles(self):
        """Apply global styles to the application"""
        self.setStyleSheet("""
            QMainWindow {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                    stop: 0 #f5f7fa, stop: 1 #c3cfe2);
            }
            QWidget {
                background: transparent;
            }
            QGroupBox {
                font-weight: bold;
                font-size: 14px;
                color: #2c3e50;
                border: 2px solid #bdc3c7;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 8px 0 8px;
            }
            QLabel {
                font-size: 12px;
                color: #2c3e50;
            }
            QCheckBox {
                font-size: 12px;
                color: #2c3e50;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 3px;
                border: 2px solid #bdc3c7;
            }
            QCheckBox::indicator:checked {
                background-color: #3498db;
                border: 2px solid #3498db;
            }
            QCheckBox::indicator:checked:hover {
                background-color: #2980b9;
                border: 2px solid #2980b9;
            }
        """)
    
    def create_merge_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # File list
        layout.addWidget(QLabel("📁 Drag and drop PDF files to merge:"))
        self.merge_list = DraggableListWidget()
        self.merge_list.setMinimumHeight(200)
        layout.addWidget(self.merge_list)
        
        # Controls
        controls_layout = QHBoxLayout()
        
        btn_add_files = StyledButton("📂 Add Files", "#27ae60", "#219a52")
        btn_add_files.clicked.connect(self.add_merge_files)
        
        btn_clear = StyledButton("🗑️ Clear List", "#e74c3c", "#c0392b")
        btn_clear.clicked.connect(self.clear_merge_list)
        
        btn_move_up = StyledButton("⬆️ Move Up", "#f39c12", "#e67e22")
        btn_move_up.clicked.connect(self.move_merge_item_up)
        
        btn_move_down = StyledButton("⬇️ Move Down", "#f39c12", "#e67e22")
        btn_move_down.clicked.connect(self.move_merge_item_down)
        
        controls_layout.addWidget(btn_add_files)
        controls_layout.addWidget(btn_clear)
        controls_layout.addWidget(btn_move_up)
        controls_layout.addWidget(btn_move_down)
        controls_layout.addStretch()
        
        layout.addLayout(controls_layout)
        
        # Merge button
        btn_merge = StyledButton("🔄 Merge PDFs", "#9b59b6", "#8e44ad")
        btn_merge.setMinimumHeight(50)
        btn_merge.setStyleSheet(btn_merge.styleSheet() + """
            QPushButton {
                font-size: 14px;
                font-weight: bold;
            }
        """)
        btn_merge.clicked.connect(self.merge_pdfs)
        layout.addWidget(btn_merge)
        
        widget.setLayout(layout)
        return widget
    
    def create_split_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        layout.addWidget(QLabel("📄 Select PDF to split:"))
        self.split_list = DraggableListWidget()
        self.split_list.setMaximumHeight(120)
        layout.addWidget(self.split_list)
        
        btn_select_split = StyledButton("📂 Select PDF File", "#3498db", "#2980b9")
        btn_select_split.clicked.connect(self.select_split_file)
        layout.addWidget(btn_select_split)
        
        # Split options
        options_group = QGroupBox("Split Options")
        options_layout = QVBoxLayout()
        
        self.split_all_pages = QCheckBox("Split all pages into individual files")
        self.split_all_pages.setChecked(True)
        options_layout.addWidget(self.split_all_pages)
        
        options_group.setLayout(options_layout)
        layout.addWidget(options_group)
        
        btn_split = StyledButton("✂️ Split PDF", "#e67e22", "#d35400")
        btn_split.setMinimumHeight(50)
        btn_split.clicked.connect(self.split_pdf)
        layout.addWidget(btn_split)
        
        widget.setLayout(layout)
        return widget
    
    def create_compress_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        layout.addWidget(QLabel("📄 Select PDF to compress:"))
        self.compress_list = DraggableListWidget()
        self.compress_list.setMaximumHeight(120)
        layout.addWidget(self.compress_list)
        
        btn_select_compress = StyledButton("📂 Select PDF File", "#3498db", "#2980b9")
        btn_select_compress.clicked.connect(self.select_compress_file)
        layout.addWidget(btn_select_compress)
        
        # Compression options
        options_group = QGroupBox("Compression Options")
        options_layout = QVBoxLayout()
        
        self.compress_images = QCheckBox("Compress images (reduce quality for smaller file size)")
        self.compress_images.setChecked(True)
        options_layout.addWidget(self.compress_images)
        
        options_group.setLayout(options_layout)
        layout.addWidget(options_group)
        
        btn_compress = StyledButton("🗜️ Compress PDF", "#f39c12", "#e67e22")
        btn_compress.setMinimumHeight(50)
        btn_compress.clicked.connect(self.compress_pdf)
        layout.addWidget(btn_compress)
        
        widget.setLayout(layout)
        return widget
    
    def create_images_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        layout.addWidget(QLabel("🖼️ Drag and drop images to convert to PDF:"))
        self.images_list = DraggableListWidget()
        self.images_list.setMinimumHeight(200)
        layout.addWidget(self.images_list)
        
        btn_add_images = StyledButton("📸 Add Images", "#27ae60", "#219a52")
        btn_add_images.clicked.connect(self.add_images)
        layout.addWidget(btn_add_images)
        
        btn_convert = StyledButton("🔄 Convert to PDF", "#9b59b6", "#8e44ad")
        btn_convert.setMinimumHeight(50)
        btn_convert.clicked.connect(self.convert_images_to_pdf)
        layout.addWidget(btn_convert)
        
        widget.setLayout(layout)
        return widget
    
    def create_annotate_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        layout.addWidget(QLabel("📄 Select PDF to annotate:"))
        self.annotate_list = DraggableListWidget()
        self.annotate_list.setMaximumHeight(120)
        layout.addWidget(self.annotate_list)
        
        btn_select_annotate = StyledButton("📂 Select PDF File", "#3498db", "#2980b9")
        btn_select_annotate.clicked.connect(self.select_annotate_file)
        layout.addWidget(btn_select_annotate)
        
        btn_annotate = StyledButton("📝 Add Annotation", "#e74c3c", "#c0392b")
        btn_annotate.setMinimumHeight(50)
        btn_annotate.clicked.connect(self.annotate_pdf)
        layout.addWidget(btn_annotate)
        
        widget.setLayout(layout)
        return widget
    
    # File selection methods (same as before, but with updated styling)
    def add_merge_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select PDF files", "", "PDF Files (*.pdf)")
        for file in files:
            self.merge_list.addItem(file)
    
    def select_split_file(self):
        file, _ = QFileDialog.getOpenFileName(self, "Select PDF file to split", "", "PDF Files (*.pdf)")
        if file:
            self.split_list.clear()
            self.split_list.addItem(file)
    
    def select_compress_file(self):
        file, _ = QFileDialog.getOpenFileName(self, "Select PDF file to compress", "", "PDF Files (*.pdf)")
        if file:
            self.compress_list.clear()
            self.compress_list.addItem(file)
    
    def add_images(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select image files", "", 
                                              "Image Files (*.png *.jpg *.jpeg *.bmp *.gif)")
        for file in files:
            self.images_list.addItem(file)
    
    def select_annotate_file(self):
        file, _ = QFileDialog.getOpenFileName(self, "Select PDF file to annotate", "", "PDF Files (*.pdf)")
        if file:
            self.annotate_list.clear()
            self.annotate_list.addItem(file)
    
    # List management methods (same as before)
    def clear_merge_list(self):
        self.merge_list.clear()
    
    def move_merge_item_up(self):
        current_row = self.merge_list.currentRow()
        if current_row > 0:
            current_item = self.merge_list.takeItem(current_row)
            self.merge_list.insertItem(current_row - 1, current_item)
            self.merge_list.setCurrentRow(current_row - 1)
    
    def move_merge_item_down(self):
        current_row = self.merge_list.currentRow()
        if current_row < self.merge_list.count() - 1 and current_row != -1:
            current_item = self.merge_list.takeItem(current_row)
            self.merge_list.insertItem(current_row + 1, current_item)
            self.merge_list.setCurrentRow(current_row + 1)
    
    # Operation methods (same as before)
    def merge_pdfs(self):
        if self.merge_list.count() < 2:
            QMessageBox.warning(self, "Warning", "Please add at least 2 PDF files to merge.")
            return
        
        output_file, _ = QFileDialog.getSaveFileName(self, "Save merged PDF as", "", "PDF Files (*.pdf)")
        if not output_file:
            return
        
        files = [self.merge_list.item(i).text() for i in range(self.merge_list.count())]
        self.start_operation("merge", files, output_file)
    
    def split_pdf(self):
        if self.split_list.count() == 0:
            QMessageBox.warning(self, "Warning", "Please select a PDF file to split.")
            return
        
        output_dir = QFileDialog.getExistingDirectory(self, "Select output directory")
        if not output_dir:
            return
        
        input_file = self.split_list.item(0).text()
        output_file = os.path.join(output_dir, "split_output.pdf")
        
        self.start_operation("split", [input_file], output_file)
    
    def compress_pdf(self):
        if self.compress_list.count() == 0:
            QMessageBox.warning(self, "Warning", "Please select a PDF file to compress.")
            return
        
        output_file, _ = QFileDialog.getSaveFileName(self, "Save compressed PDF as", "", "PDF Files (*.pdf)")
        if not output_file:
            return
        
        input_file = self.compress_list.item(0).text()
        options = {
            'compress_images': self.compress_images.isChecked()
        }
        
        self.start_operation("compress", [input_file], output_file, options)
    
    def convert_images_to_pdf(self):
        if self.images_list.count() == 0:
            QMessageBox.warning(self, "Warning", "Please add at least one image file.")
            return
        
        output_file, _ = QFileDialog.getSaveFileName(self, "Save PDF as", "", "PDF Files (*.pdf)")
        if not output_file:
            return
        
        files = [self.images_list.item(i).text() for i in range(self.images_list.count())]
        self.start_operation("images_to_pdf", files, output_file)
    
    def annotate_pdf(self):
        if self.annotate_list.count() == 0:
            QMessageBox.warning(self, "Warning", "Please select a PDF file to annotate.")
            return
        
        dialog = AnnotationDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            annotation_text = dialog.get_annotation_text()
            if not annotation_text.strip():
                QMessageBox.warning(self, "Warning", "Please enter annotation text.")
                return
            
            output_file, _ = QFileDialog.getSaveFileName(self, "Save annotated PDF as", "", "PDF Files (*.pdf)")
            if not output_file:
                return
            
            input_file = self.annotate_list.item(0).text()
            options = {
                'annotation_text': annotation_text
            }
            
            self.start_operation("add_annotation", [input_file], output_file, options)
    
    def start_operation(self, operation_type, files, output_path, options=None):
        """Start a PDF operation in a separate thread"""
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.progress_label.setText("Starting operation...")
        
        self.worker = PDFWorker(operation_type, files, output_path, options)
        self.worker.progress_updated.connect(self.progress_bar.setValue)
        self.worker.progress_message.connect(self.progress_label.setText)
        self.worker.operation_finished.connect(self.operation_completed)
        self.worker.start()
    
    def operation_completed(self, message, success):
        """Handle completion of PDF operation"""
        self.progress_bar.setVisible(False)
        
        if success:
            QMessageBox.information(self, "✅ Success", message)
            self.progress_label.setText("Operation completed successfully!")
        else:
            QMessageBox.critical(self, "❌ Error", message)
            self.progress_label.setText("Operation failed!")
        
        # Reset progress
        self.progress_bar.setValue(0)

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PDF Toolkit Pro")
    app.setApplicationVersion("1.0")
    
    # Set application style and font
    app.setStyle('Fusion')
    
    # Set modern font
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    
    window = PDFToolkit()
    window.show()
    
    sys.exit(app.exec())

if __name__ == '__main__':
    main()