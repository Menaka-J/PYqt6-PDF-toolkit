import sys
import os
import tempfile
from pathlib import Path
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QPushButton, QListWidget, QLabel, 
                            QProgressBar, QMessageBox, QFileDialog, QTabWidget,
                            QSplitter, QGroupBox, QSpinBox, QCheckBox, QTextEdit,
                            QDialog, QDialogButtonBox, QLineEdit)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QIcon, QPixmap
import fitz  # PyMuPDF
from PyPDF2 import PdfMerger, PdfWriter, PdfReader
import img2pdf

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
    """Custom list widget that supports drag and drop"""
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DragDropMode.DropOnly)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if file_path.lower().endswith(('.pdf', '.png', '.jpg', '.jpeg')):
                self.addItem(file_path)
        event.acceptProposedAction()

class AnnotationDialog(QDialog):
    """Dialog for adding annotations"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Annotation")
        self.setModal(True)
        self.resize(400, 200)
        
        layout = QVBoxLayout()
        
        # Annotation text
        layout.addWidget(QLabel("Annotation Text:"))
        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("Enter your annotation text here...")
        layout.addWidget(self.text_edit)
        
        # Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | 
                                    QDialogButtonBox.StandardButton.Cancel)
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
        
    def init_ui(self):
        self.setWindowTitle("PDF Toolkit - Merge, Split, Compress & Annotate")
        self.setGeometry(100, 100, 900, 700)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        layout = QVBoxLayout()
        central_widget.setLayout(layout)
        
        # Create tabs
        tabs = QTabWidget()
        layout.addWidget(tabs)
        
        # Merge Tab
        merge_tab = self.create_merge_tab()
        tabs.addTab(merge_tab, "Merge PDFs")
        
        # Split Tab
        split_tab = self.create_split_tab()
        tabs.addTab(split_tab, "Split PDF")
        
        # Compress Tab
        compress_tab = self.create_compress_tab()
        tabs.addTab(compress_tab, "Compress PDF")
        
        # Images to PDF Tab
        images_tab = self.create_images_tab()
        tabs.addTab(images_tab, "Images to PDF")
        
        # Annotate Tab
        annotate_tab = self.create_annotate_tab()
        tabs.addTab(annotate_tab, "Annotate PDF")
        
        # Progress section
        progress_group = QGroupBox("Progress")
        progress_layout = QVBoxLayout()
        
        self.progress_label = QLabel("Ready")
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        
        progress_layout.addWidget(self.progress_label)
        progress_layout.addWidget(self.progress_bar)
        progress_group.setLayout(progress_layout)
        layout.addWidget(progress_group)
        
    def create_merge_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # File list
        layout.addWidget(QLabel("Drag and drop PDF files to merge:"))
        self.merge_list = DraggableListWidget()
        layout.addWidget(self.merge_list)
        
        # Controls
        controls_layout = QHBoxLayout()
        
        btn_add_files = QPushButton("Add Files")
        btn_add_files.clicked.connect(self.add_merge_files)
        
        btn_clear = QPushButton("Clear List")
        btn_clear.clicked.connect(self.clear_merge_list)
        
        btn_move_up = QPushButton("Move Up")
        btn_move_up.clicked.connect(self.move_merge_item_up)
        
        btn_move_down = QPushButton("Move Down")
        btn_move_down.clicked.connect(self.move_merge_item_down)
        
        controls_layout.addWidget(btn_add_files)
        controls_layout.addWidget(btn_clear)
        controls_layout.addWidget(btn_move_up)
        controls_layout.addWidget(btn_move_down)
        controls_layout.addStretch()
        
        layout.addLayout(controls_layout)
        
        # Merge button
        btn_merge = QPushButton("Merge PDFs")
        btn_merge.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; font-weight: bold; padding: 10px; }")
        btn_merge.clicked.connect(self.merge_pdfs)
        layout.addWidget(btn_merge)
        
        widget.setLayout(layout)
        return widget
    
    def create_split_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        layout.addWidget(QLabel("Select PDF to split:"))
        self.split_list = DraggableListWidget()
        self.split_list.setMaximumHeight(100)
        layout.addWidget(self.split_list)
        
        btn_select_split = QPushButton("Select PDF File")
        btn_select_split.clicked.connect(self.select_split_file)
        layout.addWidget(btn_select_split)
        
        # Split options
        options_layout = QHBoxLayout()
        options_layout.addWidget(QLabel("Split mode:"))
        
        self.split_all_pages = QCheckBox("Split all pages (individual files)")
        self.split_all_pages.setChecked(True)
        options_layout.addWidget(self.split_all_pages)
        
        options_layout.addStretch()
        layout.addLayout(options_layout)
        
        btn_split = QPushButton("Split PDF")
        btn_split.setStyleSheet("QPushButton { background-color: #2196F3; color: white; font-weight: bold; padding: 10px; }")
        btn_split.clicked.connect(self.split_pdf)
        layout.addWidget(btn_split)
        
        widget.setLayout(layout)
        return widget
    
    def create_compress_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        layout.addWidget(QLabel("Select PDF to compress:"))
        self.compress_list = DraggableListWidget()
        self.compress_list.setMaximumHeight(100)
        layout.addWidget(self.compress_list)
        
        btn_select_compress = QPushButton("Select PDF File")
        btn_select_compress.clicked.connect(self.select_compress_file)
        layout.addWidget(btn_select_compress)
        
        # Compression options
        options_group = QGroupBox("Compression Options")
        options_layout = QVBoxLayout()
        
        self.compress_images = QCheckBox("Compress images (reduce quality)")
        self.compress_images.setChecked(True)
        options_layout.addWidget(self.compress_images)
        
        options_group.setLayout(options_layout)
        layout.addWidget(options_group)
        
        btn_compress = QPushButton("Compress PDF")
        btn_compress.setStyleSheet("QPushButton { background-color: #FF9800; color: white; font-weight: bold; padding: 10px; }")
        btn_compress.clicked.connect(self.compress_pdf)
        layout.addWidget(btn_compress)
        
        widget.setLayout(layout)
        return widget
    
    def create_images_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        layout.addWidget(QLabel("Drag and drop images to convert to PDF:"))
        self.images_list = DraggableListWidget()
        layout.addWidget(self.images_list)
        
        btn_add_images = QPushButton("Add Images")
        btn_add_images.clicked.connect(self.add_images)
        layout.addWidget(btn_add_images)
        
        btn_convert = QPushButton("Convert to PDF")
        btn_convert.setStyleSheet("QPushButton { background-color: #9C27B0; color: white; font-weight: bold; padding: 10px; }")
        btn_convert.clicked.connect(self.convert_images_to_pdf)
        layout.addWidget(btn_convert)
        
        widget.setLayout(layout)
        return widget
    
    def create_annotate_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        layout.addWidget(QLabel("Select PDF to annotate:"))
        self.annotate_list = DraggableListWidget()
        self.annotate_list.setMaximumHeight(100)
        layout.addWidget(self.annotate_list)
        
        btn_select_annotate = QPushButton("Select PDF File")
        btn_select_annotate.clicked.connect(self.select_annotate_file)
        layout.addWidget(btn_select_annotate)
        
        btn_annotate = QPushButton("Add Annotation")
        btn_annotate.setStyleSheet("QPushButton { background-color: #F44336; color: white; font-weight: bold; padding: 10px; }")
        btn_annotate.clicked.connect(self.annotate_pdf)
        layout.addWidget(btn_annotate)
        
        widget.setLayout(layout)
        return widget
    
    # File selection methods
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
    
    # List management methods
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
    
    # Operation methods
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
            QMessageBox.information(self, "Success", message)
            self.progress_label.setText("Operation completed successfully!")
        else:
            QMessageBox.critical(self, "Error", message)
            self.progress_label.setText("Operation failed!")
        
        # Reset progress
        self.progress_bar.setValue(0)

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PDF Toolkit")
    
    # Set application style
    app.setStyle('Fusion')
    
    window = PDFToolkit()
    window.show()
    
    sys.exit(app.exec())

if __name__ == '__main__':
    main()