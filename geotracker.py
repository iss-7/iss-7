import sys
import sqlite3
import pandas as pd
import folium
import os
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QTableWidget, QTableWidgetItem,
                             QPushButton, QLabel, QLineEdit, QTextEdit, QMessageBox,
                             QHeaderView, QFormLayout, QFrame, QSplitter, QTabWidget,
                             QComboBox, QProgressBar, QFileDialog, QGroupBox, QDialog, QDialogButtonBox)
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtCore import QUrl, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QPalette, QColor, QIcon


class DatabaseWorker(QThread):
    """Worker thread for database operations to prevent UI freezing"""
    progress = pyqtSignal(int)
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, function, *args, **kwargs):
        super().__init__()
        self.function = function
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            result = self.function(*self.args, **self.kwargs)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class GeoTrackerApp(QMainWindow):
    """
    Fenêtre principale de l'application GeoTracker utilisant un schéma de base de données relationnelle.
    Main window for the GeoTracker application using a relational database schema.
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle('GeoTracker - Application Géologique Complète')
        self.setGeometry(100, 100, 1800, 1000)
        self.conn = None
        self.cursor = None
        self.db_name = 'geology_relational_full.db'
        self.map_file = 'geology_relational_full.html'
        self.current_collar_id = None  # Store the selected borehole ID

        # Set application style
        self.setup_styles()

        self.setup_db()
        self.setup_ui()
        self.load_lookup_tables()
        self.load_boreholes()

    def setup_styles(self):
        """Configure application-wide styling"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f7fa;
            }
            QFrame {
                background-color: white;
                border-radius: 8px;
                border: 1px solid #d1d8e0;
            }
            QTableWidget {
                background-color: white;
                gridline-color: #d1d8e0;
                border: 1px solid #d1d8e0;
                border-radius: 4px;
            }
            QTableWidget::item {
                padding: 6px;
                border-bottom: 1px solid #f1f2f6;
            }
            QTableWidget::item:selected {
                background-color: #4b7bec;
                color: white;
            }
            QHeaderView::section {
                background-color: #4b7bec;
                color: white;
                padding: 6px;
                border: none;
                font-weight: bold;
            }
            QPushButton {
                background-color: #4b7bec;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3867d6;
            }
            QPushButton:pressed {
                background-color: #2f5bb9;
            }
            QPushButton:disabled {
                background-color: #a5b1c2;
            }
            QLineEdit, QTextEdit {
                padding: 8px;
                border: 1px solid #d1d8e0;
                border-radius: 4px;
                background-color: white;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 2px solid #4b7bec;
            }
            QComboBox {
                padding: 8px;
                border: 1px solid #d1d8e0;
                border-radius: 4px;
                background-color: white;
            }
            QComboBox:focus {
                border: 2px solid #4b7bec;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 20px;
                border-left-width: 1px;
                border-left-color: #d1d8e0;
                border-left-style: solid;
            }
            QTabWidget::pane {
                border: 1px solid #d1d8e0;
                border-radius: 4px;
                background: white;
                margin: 0px;
            }
            QTabBar::tab {
                background: #e0e6ed;
                border: 1px solid #d1d8e0;
                padding: 8px 16px;
                margin-right: 2px;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background: white;
                border-bottom-color: white;
            }
            QLabel {
                color: #2d3748;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #d1d8e0;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QProgressBar {
                border: 1px solid #d1d8e0;
                border-radius: 4px;
                text-align: center;
                background-color: #f1f2f6;
            }
            QProgressBar::chunk {
                background-color: #4b7bec;
                width: 10px;
            }
        """)

        # Set font
        font = QFont("Segoe UI", 10)
        QApplication.setFont(font)

    def setup_db(self):
        """
        Connect to the SQLite database and create all tables based on the user's schema.
        We'll use a simplified DHCollar table as the central table for this application.
        """
        try:
            self.conn = sqlite3.connect(self.db_name)
            self.cursor = self.conn.cursor()

            # Enable foreign key constraints
            self.cursor.execute("PRAGMA foreign_keys = ON")

            # Table 1: tblDHCollar - Main borehole data (simplified for app's central point)
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblDHCollar (
                    DHID INTEGER PRIMARY KEY AUTOINCREMENT,
                    DHName TEXT NOT NULL UNIQUE,
                    Latitude REAL NOT NULL,
                    Longitude REAL NOT NULL,
                    Description TEXT,
                    Elevation REAL,
                    Depth REAL,
                    DateDrilled DATE
                )
            ''')

            # Table 2: tblLIBLithCode - Lookup table for lithology codes
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblLIBLithCode (
                    Code TEXT PRIMARY KEY,
                    Description TEXT
                )
            ''')

            # Table 3: tblLIBColourCode - Lookup table for colors
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblLIBColourCode (
                    Code TEXT PRIMARY KEY,
                    Description TEXT
                )
            ''')

            # Table 4: tblDHLithology - Lithology data linked to DHCollar and lookup tables
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblDHLithology (
                    DataSet TEXT,
                    Hole_ID TEXT,
                    mFrom REAL,
                    mTo REAL,
                    Litho1 TEXT,
                    Litho2 TEXT,
                    ColorCode TEXT,
                    Description TEXT,
                    PRIMARY KEY (DataSet, Hole_ID, mFrom),
                    FOREIGN KEY(Hole_ID) REFERENCES tblDHCollar(DHName) ON DELETE CASCADE,
                    FOREIGN KEY(Litho1) REFERENCES tblLIBLithCode(Code),
                    FOREIGN KEY(ColorCode) REFERENCES tblLIBColourCode(Code)
                )
            ''')

            # Table 5: tblDHGeotech - Geotechnical data linked to DHCollar
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblDHGeotech (
                    DataSet TEXT,
                    Hole_ID TEXT,
                    mFrom REAL,
                    TestType TEXT,
                    TestValue REAL,
                    TestUnit TEXT,
                    Notes TEXT,
                    PRIMARY KEY (DataSet, Hole_ID, mFrom),
                    FOREIGN KEY(Hole_ID) REFERENCES tblDHCollar(DHName) ON DELETE CASCADE
                )
            ''')

            # Table 6: tblDHSurv - Survey data linked to DHCollar
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblDHSurv (
                    DataSet TEXT,
                    Hole_ID TEXT,
                    Depth REAL NOT NULL,
                    Inclination REAL,
                    Azimuth REAL,
                    DHSurvey_Method TEXT,
                    PRIMARY KEY (DataSet, Hole_ID, Depth),
                    FOREIGN KEY(Hole_ID) REFERENCES tblDHCollar(DHName) ON DELETE CASCADE
                )
            ''')

            # Table 7: tblLIBMinCode - Lookup table for mineral codes
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblLIBMinCode (
                    Code TEXT PRIMARY KEY,
                    Description TEXT
                )
            ''')

            # Table 8: tblLIBStructType - Lookup table for structure types
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblLIBStructType (
                    Code TEXT PRIMARY KEY,
                    Description TEXT
                )
            ''')

            # Table 9: tblDHStructureOrient - Structural orientation data
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS tblDHStructureOrient (
                    DataSet TEXT,
                    Hole_ID TEXT,
                    Depth REAL,
                    Structure_Type TEXT,
                    Dip REAL,
                    Dip_Direction REAL,
                    Min1 TEXT,
                    Min2 TEXT,
                    Notes TEXT,
                    PRIMARY KEY (DataSet, Hole_ID, Depth, Structure_Type),
                    FOREIGN KEY(Hole_ID) REFERENCES tblDHCollar(DHName) ON DELETE CASCADE,
                    FOREIGN KEY(Structure_Type) REFERENCES tblLIBStructType(Code),
                    FOREIGN KEY(Min1) REFERENCES tblLIBMinCode(Code),
                    FOREIGN KEY(Min2) REFERENCES tblLIBMinCode(Code)
                )
            ''')

            # --- Populate lookup tables with sample data if empty ---
            self.cursor.execute("SELECT COUNT(*) FROM tblLIBLithCode")
            if self.cursor.fetchone()[0] == 0:
                lith_codes = [
                    ('AND', 'Andésite'), ('BAS', 'Basalte'), ('GRAN', 'Granite'),
                    ('GNE', 'Gneiss'), ('SCH', 'Schiste'), ('SST', 'Grès'),
                    ('CAL', 'Calcaire'), ('ARG', 'Argile'), ('SLT', 'Siltstone'),
                    ('CON', 'Conglomérat'), ('DOL', 'Dolomie'), ('MAR', 'Marbre')
                ]
                self.cursor.executemany("INSERT INTO tblLIBLithCode (Code, Description) VALUES (?, ?)", lith_codes)

            self.cursor.execute("SELECT COUNT(*) FROM tblLIBColourCode")
            if self.cursor.fetchone()[0] == 0:
                colors = [
                    ('RED', 'Rouge'), ('GRN', 'Vert'), ('BLU', 'Bleu'),
                    ('YEL', 'Jaune'), ('BLK', 'Noir'), ('WHT', 'Blanc'),
                    ('GRY', 'Gris'), ('BRN', 'Brun'), ('ONG', 'Orange'),
                    ('PUR', 'Pourpre'), ('PNK', 'Rose')
                ]
                self.cursor.executemany("INSERT INTO tblLIBColourCode (Code, Description) VALUES (?, ?)", colors)

            self.cursor.execute("SELECT COUNT(*) FROM tblLIBMinCode")
            if self.cursor.fetchone()[0] == 0:
                min_codes = [
                    ('PY', 'Pyrite'), ('QZ', 'Quartz'), ('CAL', 'Calcite'),
                    ('CHL', 'Chlorite'), ('SPH', 'Sphalerite'), ('GN', 'Galène'),
                    ('CP', 'Chalcopyrite'), ('AU', 'Or'), ('AG', 'Argent'),
                    ('MOL', 'Molybdénite'), ('MAG', 'Magnétite'), ('HEM', 'Hématite')
                ]
                self.cursor.executemany("INSERT INTO tblLIBMinCode (Code, Description) VALUES (?, ?)", min_codes)

            self.cursor.execute("SELECT COUNT(*) FROM tblLIBStructType")
            if self.cursor.fetchone()[0] == 0:
                struct_types = [
                    ('VEIN', 'Veine'), ('FRACT', 'Fracture'), ('FAULT', 'Faille'),
                    ('FOL', 'Foliation'), ('JOINT', 'Joint'), ('SCHI', 'Schistosité'),
                    ('BAND', 'Rubanement'), ('BREC', 'Brèche')
                ]
                self.cursor.executemany("INSERT INTO tblLIBStructType (Code, Description) VALUES (?, ?)", struct_types)

            self.conn.commit()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données",
                                 f"Impossible de se connecter à la base de données: {e}")
            sys.exit(1)

    def setup_ui(self):
        """
        Set up the graphical user interface components.
        """
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)

        # Create a status bar
        self.statusBar().showMessage("Prêt")
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(200)
        self.progress_bar.setVisible(False)
        self.statusBar().addPermanentWidget(self.progress_bar)

        # Splitter to allow resizing of panels
        splitter = QSplitter(Qt.Horizontal)

        # --- Left Panel: Borehole management and form ---
        self.left_panel = QFrame()
        self.left_panel.setFrameShape(QFrame.StyledPanel)
        self.left_panel_layout = QVBoxLayout(self.left_panel)
        self.left_panel_layout.setSpacing(10)
        self.left_panel_layout.setContentsMargins(12, 12, 12, 12)

        # Borehole Table Group
        borehole_table_group = QGroupBox("Forages")
        borehole_table_layout = QVBoxLayout(borehole_table_group)

        # Search box
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Rechercher un forage...")
        self.search_input.textChanged.connect(self.filter_boreholes)
        search_layout.addWidget(QLabel("Recherche:"))
        search_layout.addWidget(self.search_input)
        borehole_table_layout.addLayout(search_layout)

        # Borehole Table
        self.collar_table = QTableWidget()
        self.collar_table.setColumnCount(5)
        self.collar_table.setHorizontalHeaderLabels(['ID', 'Nom', 'Latitude', 'Longitude', 'Description'])
        self.collar_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.collar_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.collar_table.itemClicked.connect(self.populate_collar_fields)
        borehole_table_layout.addWidget(self.collar_table)
        self.left_panel_layout.addWidget(borehole_table_group)

        # Borehole Input Form Group
        borehole_form_group = QGroupBox("Détails du Forage")
        borehole_form_layout = QFormLayout(borehole_form_group)
        borehole_form_layout.setRowWrapPolicy(QFormLayout.WrapAllRows)

        self.dh_name_input = QLineEdit()
        self.lat_input = QLineEdit()
        self.lng_input = QLineEdit()
        self.elevation_input = QLineEdit()
        self.depth_input = QLineEdit()
        self.date_input = QLineEdit()
        self.date_input.setPlaceholderText("YYYY-MM-DD")
        self.description_input = QTextEdit()
        self.description_input.setMaximumHeight(100)

        borehole_form_layout.addRow("Nom du Forage*:", self.dh_name_input)
        borehole_form_layout.addRow("Latitude*:", self.lat_input)
        borehole_form_layout.addRow("Longitude*:", self.lng_input)
        borehole_form_layout.addRow("Élévation (m):", self.elevation_input)
        borehole_form_layout.addRow("Profondeur (m):", self.depth_input)
        borehole_form_layout.addRow("Date de forage:", self.date_input)
        borehole_form_layout.addRow("Description:", self.description_input)

        self.left_panel_layout.addWidget(borehole_form_group)

        # Borehole Buttons
        self.collar_button_layout = QHBoxLayout()
        self.add_collar_btn = QPushButton('Ajouter Forage')
        self.add_collar_btn.clicked.connect(self.add_collar)
        self.update_collar_btn = QPushButton('Modifier Forage')
        self.update_collar_btn.clicked.connect(self.update_collar)
        self.update_collar_btn.setEnabled(False)
        self.delete_collar_btn = QPushButton('Supprimer Forage')
        self.delete_collar_btn.clicked.connect(self.delete_collar)
        self.collar_button_layout.addWidget(self.add_collar_btn)
        self.collar_button_layout.addWidget(self.update_collar_btn)
        self.collar_button_layout.addWidget(self.delete_collar_btn)
        self.left_panel_layout.addLayout(self.collar_button_layout)

        splitter.addWidget(self.left_panel)

        # --- Right Panel: Tabbed views for detailed data and map ---
        self.right_panel = QFrame()
        self.right_panel.setFrameShape(QFrame.StyledPanel)
        self.right_panel_layout = QVBoxLayout(self.right_panel)
        self.right_panel_layout.setSpacing(10)
        self.right_panel_layout.setContentsMargins(12, 12, 12, 12)

        self.tab_widget = QTabWidget()

        # --- Lithology Tab ---
        self.lithology_tab = QWidget()
        self.lithology_layout = QVBoxLayout(self.lithology_tab)
        self.lithology_label = QLabel("Détails de Lithologie")
        self.lithology_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2d3748;")
        self.lithology_layout.addWidget(self.lithology_label)

        # Lithology Table
        self.lithology_table = QTableWidget()
        self.lithology_table.setColumnCount(7)
        self.lithology_table.setHorizontalHeaderLabels(
            ['DataSet', 'Hole_ID', 'De (m)', 'À (m)', 'Litho1', 'Couleur', 'Description'])
        self.lithology_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.lithology_layout.addWidget(self.lithology_table)

        # Lithology Form
        lithology_form_group = QGroupBox("Ajouter/Modifier une Entrée de Lithologie")
        self.lithology_form_layout = QFormLayout(lithology_form_group)

        self.litho_dataset_input = QLineEdit()
        self.litho_mfrom_input = QLineEdit()
        self.litho_mto_input = QLineEdit()
        self.litho1_combo = QComboBox()
        self.color_combo = QComboBox()
        self.litho_description_input = QTextEdit()
        self.litho_description_input.setMaximumHeight(60)

        self.lithology_form_layout.addRow("DataSet*:", self.litho_dataset_input)
        self.lithology_form_layout.addRow("De (m)*:", self.litho_mfrom_input)
        self.lithology_form_layout.addRow("À (m):", self.litho_mto_input)
        self.lithology_form_layout.addRow("Lithologie*:", self.litho1_combo)
        self.lithology_form_layout.addRow("Couleur:", self.color_combo)
        self.lithology_form_layout.addRow("Description:", self.litho_description_input)

        self.lithology_layout.addWidget(lithology_form_group)

        # Lithology Buttons
        self.lithology_button_layout = QHBoxLayout()
        self.add_litho_btn = QPushButton('Ajouter Lithologie')
        self.add_litho_btn.clicked.connect(self.add_lithology)
        self.update_litho_btn = QPushButton('Modifier Lithologie')
        self.update_litho_btn.clicked.connect(self.update_lithology)
        self.update_litho_btn.setEnabled(False)
        self.delete_litho_btn = QPushButton('Supprimer Lithologie')
        self.delete_litho_btn.clicked.connect(self.delete_lithology)
        self.lithology_button_layout.addWidget(self.add_litho_btn)
        self.lithology_button_layout.addWidget(self.update_litho_btn)
        self.lithology_button_layout.addWidget(self.delete_litho_btn)
        self.lithology_layout.addLayout(self.lithology_button_layout)

        # --- Geotech Tab ---
        self.geotech_tab = QWidget()
        self.geotech_layout = QVBoxLayout(self.geotech_tab)
        self.geotech_label = QLabel("Détails Géotechniques")
        self.geotech_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2d3748;")
        self.geotech_layout.addWidget(self.geotech_label)

        # Geotech Table
        self.geotech_table = QTableWidget()
        self.geotech_table.setColumnCount(7)
        self.geotech_table.setHorizontalHeaderLabels(
            ['DataSet', 'Hole_ID', 'Profondeur (m)', 'Type de Test', 'Valeur', 'Unités', 'Notes'])
        self.geotech_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.geotech_layout.addWidget(self.geotech_table)

        # Geotech Form
        geotech_form_group = QGroupBox("Ajouter/Modifier une Donnée Géotechnique")
        self.geotech_form_layout = QFormLayout(geotech_form_group)

        self.geotech_dataset_input = QLineEdit()
        self.geotech_mfrom_input = QLineEdit()
        self.test_type_input = QLineEdit()
        self.test_value_input = QLineEdit()
        self.test_unit_input = QLineEdit()
        self.geotech_notes_input = QTextEdit()
        self.geotech_notes_input.setMaximumHeight(60)

        self.geotech_form_layout.addRow("DataSet*:", self.geotech_dataset_input)
        self.geotech_form_layout.addRow("Profondeur (m)*:", self.geotech_mfrom_input)
        self.geotech_form_layout.addRow("Type de Test*:", self.test_type_input)
        self.geotech_form_layout.addRow("Valeur*:", self.test_value_input)
        self.geotech_form_layout.addRow("Unités:", self.test_unit_input)
        self.geotech_form_layout.addRow("Notes:", self.geotech_notes_input)

        self.geotech_layout.addWidget(geotech_form_group)

        # Geotech Buttons
        self.geotech_button_layout = QHBoxLayout()
        self.add_geotech_btn = QPushButton('Ajouter Donnée')
        self.add_geotech_btn.clicked.connect(self.add_geotech_data)
        self.update_geotech_btn = QPushButton('Modifier Donnée')
        self.update_geotech_btn.clicked.connect(self.update_geotech_data)
        self.update_geotech_btn.setEnabled(False)
        self.delete_geotech_btn = QPushButton('Supprimer Donnée')
        self.delete_geotech_btn.clicked.connect(self.delete_geotech_data)
        self.geotech_button_layout.addWidget(self.add_geotech_btn)
        self.geotech_button_layout.addWidget(self.update_geotech_btn)
        self.geotech_button_layout.addWidget(self.delete_geotech_btn)
        self.geotech_layout.addLayout(self.geotech_button_layout)

        # --- Survey Tab ---
        self.surv_tab = QWidget()
        self.surv_layout = QVBoxLayout(self.surv_tab)
        self.surv_label = QLabel("Détails de Levé")
        self.surv_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2d3748;")
        self.surv_layout.addWidget(self.surv_label)

        # Survey Table
        self.surv_table = QTableWidget()
        self.surv_table.setColumnCount(6)
        self.surv_table.setHorizontalHeaderLabels(
            ['DataSet', 'Hole_ID', 'Profondeur (m)', 'Inclinaison (°)', 'Azimut (°)', 'Méthode'])
        self.surv_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.surv_layout.addWidget(self.surv_table)

        # Survey Form
        surv_form_group = QGroupBox("Ajouter/Modifier un Levé")
        self.surv_form_layout = QFormLayout(surv_form_group)

        self.surv_dataset_input = QLineEdit()
        self.surv_depth_input = QLineEdit()
        self.surv_inclination_input = QLineEdit()
        self.surv_azimuth_input = QLineEdit()
        self.surv_method_input = QLineEdit()

        self.surv_form_layout.addRow("DataSet*:", self.surv_dataset_input)
        self.surv_form_layout.addRow("Profondeur (m)*:", self.surv_depth_input)
        self.surv_form_layout.addRow("Inclinaison (°):", self.surv_inclination_input)
        self.surv_form_layout.addRow("Azimut (°):", self.surv_azimuth_input)
        self.surv_form_layout.addRow("Méthode:", self.surv_method_input)

        self.surv_layout.addWidget(surv_form_group)

        # Survey Buttons
        self.surv_button_layout = QHBoxLayout()
        self.add_surv_btn = QPushButton('Ajouter Levé')
        self.add_surv_btn.clicked.connect(self.add_surv_data)
        self.update_surv_btn = QPushButton('Modifier Levé')
        self.update_surv_btn.clicked.connect(self.update_surv_data)
        self.update_surv_btn.setEnabled(False)
        self.delete_surv_btn = QPushButton('Supprimer Levé')
        self.delete_surv_btn.clicked.connect(self.delete_surv_data)
        self.surv_button_layout.addWidget(self.add_surv_btn)
        self.surv_button_layout.addWidget(self.update_surv_btn)
        self.surv_button_layout.addWidget(self.delete_surv_btn)
        self.surv_layout.addLayout(self.surv_button_layout)

        # --- Structural Orientation Tab ---
        self.structure_tab = QWidget()
        self.structure_layout = QVBoxLayout(self.structure_tab)
        self.structure_label = QLabel("Détails de l'Orientation Structurelle")
        self.structure_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2d3748;")
        self.structure_layout.addWidget(self.structure_label)

        # Structure Table
        self.structure_table = QTableWidget()
        self.structure_table.setColumnCount(9)
        self.structure_table.setHorizontalHeaderLabels(
            ['DataSet', 'Hole_ID', 'Profondeur (m)', 'Type', 'Plongement (°)', 'Direction (°)', 'Minéral 1',
             'Minéral 2', 'Notes'])
        self.structure_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.structure_layout.addWidget(self.structure_table)

        # Structure Form
        structure_form_group = QGroupBox("Ajouter/Modifier une Orientation Structurelle")
        self.structure_form_layout = QFormLayout(structure_form_group)

        self.struct_dataset_input = QLineEdit()
        self.struct_depth_input = QLineEdit()
        self.struct_type_combo = QComboBox()
        self.struct_dip_input = QLineEdit()
        self.struct_dip_dir_input = QLineEdit()
        self.struct_min1_combo = QComboBox()
        self.struct_min2_combo = QComboBox()
        self.struct_notes_input = QTextEdit()
        self.struct_notes_input.setMaximumHeight(60)

        self.structure_form_layout.addRow("DataSet*:", self.struct_dataset_input)
        self.structure_form_layout.addRow("Profondeur (m)*:", self.struct_depth_input)
        self.structure_form_layout.addRow("Type de Structure*:", self.struct_type_combo)
        self.structure_form_layout.addRow("Plongement (°):", self.struct_dip_input)
        self.structure_form_layout.addRow("Direction du Plongement (°):", self.struct_dip_dir_input)
        self.structure_form_layout.addRow("Minéral 1:", self.struct_min1_combo)
        self.structure_form_layout.addRow("Minéral 2:", self.struct_min2_combo)
        self.structure_form_layout.addRow("Notes:", self.struct_notes_input)

        self.structure_layout.addWidget(structure_form_group)

        # Structure Buttons
        self.structure_button_layout = QHBoxLayout()
        self.add_structure_btn = QPushButton('Ajouter Structure')
        self.add_structure_btn.clicked.connect(self.add_structure_data)
        self.update_structure_btn = QPushButton('Modifier Structure')
        self.update_structure_btn.clicked.connect(self.update_structure_data)
        self.update_structure_btn.setEnabled(False)
        self.delete_structure_btn = QPushButton('Supprimer Structure')
        self.delete_structure_btn.clicked.connect(self.delete_structure_data)
        self.structure_button_layout.addWidget(self.add_structure_btn)
        self.structure_button_layout.addWidget(self.update_structure_btn)
        self.structure_button_layout.addWidget(self.delete_structure_btn)
        self.structure_layout.addLayout(self.structure_button_layout)

        # Add tabs to the tab widget
        self.tab_widget.addTab(self.lithology_tab, "Lithologie")
        self.tab_widget.addTab(self.geotech_tab, "Géotechnique")
        self.tab_widget.addTab(self.surv_tab, "Levé")
        self.tab_widget.addTab(self.structure_tab, "Structure")

        self.right_panel_layout.addWidget(self.tab_widget)

        # Map view
        map_group = QGroupBox("Carte des Forages")
        map_layout = QVBoxLayout(map_group)
        self.map_view = QWebEngineView()
        map_layout.addWidget(self.map_view)
        self.right_panel_layout.addWidget(map_group)

        splitter.addWidget(self.right_panel)

        self.main_layout.addWidget(splitter)

        # Export/Import buttons at the bottom of the main layout
        button_layout = QHBoxLayout()
        self.export_data_btn = QPushButton('Exporter les données vers Excel')
        self.export_data_btn.clicked.connect(self.export_data)
        self.import_data_btn = QPushButton('Importer des données')
        self.import_data_btn.clicked.connect(self.import_data)
        self.generate_report_btn = QPushButton('Générer un Rapport')
        self.generate_report_btn.clicked.connect(self.generate_report)
        button_layout.addWidget(self.export_data_btn)
        button_layout.addWidget(self.import_data_btn)
        button_layout.addWidget(self.generate_report_btn)
        self.main_layout.addLayout(button_layout)

        # Set initial splitter sizes
        splitter.setSizes([400, 1000])

    def load_lookup_tables(self):
        """
        Load data from lookup tables into the QComboBoxes.
        """
        try:
            # Load Lithology codes
            self.cursor.execute("SELECT Code, Description FROM tblLIBLithCode ORDER BY Description")
            self.litho1_combo.clear()
            for code, description in self.cursor.fetchall():
                self.litho1_combo.addItem(f"{code} - {description}", code)

            # Load Color codes
            self.cursor.execute("SELECT Code, Description FROM tblLIBColourCode ORDER BY Description")
            self.color_combo.clear()
            for code, description in self.cursor.fetchall():
                self.color_combo.addItem(f"{code} - {description}", code)

            # Load Mineral codes
            self.cursor.execute("SELECT Code, Description FROM tblLIBMinCode ORDER BY Description")
            self.struct_min1_combo.clear()
            self.struct_min2_combo.clear()
            self.struct_min1_combo.addItem("", "")
            self.struct_min2_combo.addItem("", "")
            for code, description in self.cursor.fetchall():
                self.struct_min1_combo.addItem(f"{code} - {description}", code)
                self.struct_min2_combo.addItem(f"{code} - {description}", code)

            # Load Structure Type codes
            self.cursor.execute("SELECT Code, Description FROM tblLIBStructType ORDER BY Description")
            self.struct_type_combo.clear()
            for code, description in self.cursor.fetchall():
                self.struct_type_combo.addItem(f"{code} - {description}", code)

        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données",
                                 f"Impossible de charger les tables de référence: {e}")

    def filter_boreholes(self):
        """Filter boreholes based on search text"""
        search_text = self.search_input.text().lower()
        for row in range(self.collar_table.rowCount()):
            match = False
            for col in range(self.collar_table.columnCount()):
                item = self.collar_table.item(row, col)
                if item and search_text in item.text().lower():
                    match = True
                    break
            self.collar_table.setRowHidden(row, not match)

    def clear_forms(self):
        """Clear all input forms."""
        self.dh_name_input.clear()
        self.lat_input.clear()
        self.lng_input.clear()
        self.elevation_input.clear()
        self.depth_input.clear()
        self.date_input.clear()
        self.description_input.clear()

        self.litho_dataset_input.clear()
        self.litho_mfrom_input.clear()
        self.litho_mto_input.clear()
        self.litho_description_input.clear()

        self.geotech_dataset_input.clear()
        self.geotech_mfrom_input.clear()
        self.test_type_input.clear()
        self.test_value_input.clear()
        self.test_unit_input.clear()
        self.geotech_notes_input.clear()

        self.surv_dataset_input.clear()
        self.surv_depth_input.clear()
        self.surv_inclination_input.clear()
        self.surv_azimuth_input.clear()
        self.surv_method_input.clear()

        self.struct_dataset_input.clear()
        self.struct_depth_input.clear()
        self.struct_dip_input.clear()
        self.struct_dip_dir_input.clear()
        self.struct_notes_input.clear()

        self.current_collar_id = None
        self.add_collar_btn.setEnabled(True)
        self.update_collar_btn.setEnabled(False)

    def load_boreholes(self):
        """
        Load all boreholes from tblDHCollar and populate the table.
        """
        try:
            self.cursor.execute(
                "SELECT DHID, DHName, Latitude, Longitude, Description FROM tblDHCollar ORDER BY DHName")
            rows = self.cursor.fetchall()

            self.collar_table.setRowCount(len(rows))
            for row_idx, row_data in enumerate(rows):
                for col_idx, item in enumerate(row_data):
                    self.collar_table.setItem(row_idx, col_idx, QTableWidgetItem(str(item)))

            self.create_map()
            self.lithology_table.clearContents()
            self.lithology_table.setRowCount(0)
            self.geotech_table.clearContents()
            self.geotech_table.setRowCount(0)
            self.surv_table.clearContents()
            self.surv_table.setRowCount(0)
            self.structure_table.clearContents()
            self.structure_table.setRowCount(0)
            self.clear_forms()

            self.statusBar().showMessage(f"{len(rows)} forages chargés")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Erreur lors du chargement des forages: {e}")

    def load_lithology(self, dh_name):
        """
        Load lithology data for a specific borehole.
        """
        try:
            self.cursor.execute("""
                SELECT DataSet, Hole_ID, mFrom, mTo, Litho1, ColorCode, Description 
                FROM tblDHLithology WHERE Hole_ID=? ORDER BY mFrom
            """, (dh_name,))
            rows = self.cursor.fetchall()

            self.lithology_table.setRowCount(len(rows))
            for row_idx, row_data in enumerate(rows):
                for col_idx, item in enumerate(row_data):
                    self.lithology_table.setItem(row_idx, col_idx,
                                                 QTableWidgetItem(str(item) if item is not None else ""))
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Erreur lors du chargement de la lithologie: {e}")

    def load_geotech_data(self, dh_name):
        """
        Load geotechnical data for a specific borehole.
        """
        try:
            self.cursor.execute("""
                SELECT DataSet, Hole_ID, mFrom, TestType, TestValue, TestUnit, Notes 
                FROM tblDHGeotech WHERE Hole_ID=? ORDER BY mFrom
            """, (dh_name,))
            rows = self.cursor.fetchall()

            self.geotech_table.setRowCount(len(rows))
            for row_idx, row_data in enumerate(rows):
                for col_idx, item in enumerate(row_data):
                    self.geotech_table.setItem(row_idx, col_idx,
                                               QTableWidgetItem(str(item) if item is not None else ""))
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données",
                                 f"Erreur lors du chargement des données géotechniques: {e}")

    def load_surv_data(self, dh_name):
        """
        Load survey data for a specific borehole.
        """
        try:
            self.cursor.execute("""
                SELECT DataSet, Hole_ID, Depth, Inclination, Azimuth, DHSurvey_Method 
                FROM tblDHSurv WHERE Hole_ID=? ORDER BY Depth
            """, (dh_name,))
            rows = self.cursor.fetchall()

            self.surv_table.setRowCount(len(rows))
            for row_idx, row_data in enumerate(rows):
                for col_idx, item in enumerate(row_data):
                    self.surv_table.setItem(row_idx, col_idx, QTableWidgetItem(str(item) if item is not None else ""))
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données",
                                 f"Erreur lors du chargement des données de levé: {e}")

    def load_structure_data(self, dh_name):
        """
        Load structural orientation data for a specific borehole.
        """
        try:
            self.cursor.execute("""
                SELECT DataSet, Hole_ID, Depth, Structure_Type, Dip, Dip_Direction, Min1, Min2, Notes 
                FROM tblDHStructureOrient WHERE Hole_ID=? ORDER BY Depth
            """, (dh_name,))
            rows = self.cursor.fetchall()

            self.structure_table.setRowCount(len(rows))
            for row_idx, row_data in enumerate(rows):
                for col_idx, item in enumerate(row_data):
                    self.structure_table.setItem(row_idx, col_idx,
                                                 QTableWidgetItem(str(item) if item is not None else ""))
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données",
                                 f"Erreur lors du chargement des données structurales: {e}")

    def populate_collar_fields(self):
        """
        Fill borehole input fields and load related data for the selected borehole.
        """
        selected_row = self.collar_table.currentRow()
        if selected_row >= 0:
            self.current_collar_id = self.collar_table.item(selected_row, 0).text()
            dh_name = self.collar_table.item(selected_row, 1).text()
            lat = self.collar_table.item(selected_row, 2).text()
            lng = self.collar_table.item(selected_row, 3).text()

            self.dh_name_input.setText(dh_name)
            self.lat_input.setText(lat)
            self.lng_input.setText(lng)

            self.cursor.execute("SELECT Description, Elevation, Depth, DateDrilled FROM tblDHCollar WHERE DHID=?",
                                (self.current_collar_id,))
            result = self.cursor.fetchone()
            if result:
                desc, elevation, depth, date_drilled = result
                self.description_input.setText(desc if desc else "")
                self.elevation_input.setText(str(elevation) if elevation is not None else "")
                self.depth_input.setText(str(depth) if depth is not None else "")
                self.date_input.setText(date_drilled if date_drilled else "")

            self.load_lithology(dh_name)
            self.load_geotech_data(dh_name)
            self.load_surv_data(dh_name)
            self.load_structure_data(dh_name)
            self.lithology_label.setText(f"Détails de Lithologie pour Forage {dh_name}")
            self.geotech_label.setText(f"Détails Géotechniques pour Forage {dh_name}")
            self.surv_label.setText(f"Détails de Levé pour Forage {dh_name}")
            self.structure_label.setText(f"Détails de Structure pour Forage {dh_name}")
            self.tab_widget.setCurrentIndex(0)  # Switch to Lithology tab

            self.add_collar_btn.setEnabled(False)
            self.update_collar_btn.setEnabled(True)

    def validate_coordinates(self, lat, lng):
        """Validate latitude and longitude values"""
        try:
            lat_f = float(lat)
            lng_f = float(lng)
            if not (-90 <= lat_f <= 90) or not (-180 <= lng_f <= 180):
                return False, "Latitude must be between -90 and 90, Longitude between -180 and 180"
            return True, ""
        except ValueError:
            return False, "Latitude and Longitude must be numeric values"

    def add_collar(self):
        """
        Add a new borehole to tblDHCollar.
        """
        dh_name = self.dh_name_input.text().strip()
        description = self.description_input.toPlainText().strip()
        elevation = self.elevation_input.text().strip()
        depth = self.depth_input.text().strip()
        date_drilled = self.date_input.text().strip()

        try:
            latitude = self.lat_input.text().strip()
            longitude = self.lng_input.text().strip()

            # Validate coordinates
            valid, error_msg = self.validate_coordinates(latitude, longitude)
            if not valid:
                QMessageBox.warning(self, "Erreur de saisie", error_msg)
                return

            latitude_f = float(latitude)
            longitude_f = float(longitude)

        except (ValueError, TypeError):
            QMessageBox.warning(self, "Erreur de saisie", "Veuillez entrer des coordonnées valides.")
            return

        if not dh_name or latitude == "" or longitude == "":
            QMessageBox.warning(self, "Erreur de saisie", "Le nom du forage et les coordonnées sont obligatoires.")
            return

        try:
            # Check if elevation and depth are numeric if provided
            elevation_f = float(elevation) if elevation != "" else None
            depth_f = float(depth) if depth != "" else None

            self.cursor.execute(
                "INSERT INTO tblDHCollar (DHName, Latitude, Longitude, Description, Elevation, Depth, DateDrilled) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (dh_name, latitude_f, longitude_f, description, elevation_f, depth_f, date_drilled))
            self.conn.commit()
            self.load_boreholes()
            self.clear_forms()
            self.statusBar().showMessage(f"Forage '{dh_name}' ajouté avec succès")
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Erreur", "Un forage avec ce nom existe déjà.")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de l'ajout du forage: {e}")

    def update_collar(self):
        """
        Update an existing borehole in tblDHCollar.
        """
        if not self.current_collar_id:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner un forage à modifier.")
            return

        dh_name = self.dh_name_input.text().strip()
        description = self.description_input.toPlainText().strip()
        elevation = self.elevation_input.text().strip()
        depth = self.depth_input.text().strip()
        date_drilled = self.date_input.text().strip()

        try:
            latitude = self.lat_input.text().strip()
            longitude = self.lng_input.text().strip()

            # Validate coordinates
            valid, error_msg = self.validate_coordinates(latitude, longitude)
            if not valid:
                QMessageBox.warning(self, "Erreur de saisie", error_msg)
                return

            latitude_f = float(latitude)
            longitude_f = float(longitude)

        except (ValueError, TypeError):
            QMessageBox.warning(self, "Erreur de saisie", "Veuillez entrer des coordonnées valides.")
            return

        if not dh_name or latitude == "" or longitude == "":
            QMessageBox.warning(self, "Erreur de saisie", "Le nom du forage et les coordonnées sont obligatoires.")
            return

        try:
            # Check if elevation and depth are numeric if provided
            elevation_f = float(elevation) if elevation != "" else None
            depth_f = float(depth) if depth != "" else None

            self.cursor.execute(
                "UPDATE tblDHCollar SET DHName=?, Latitude=?, Longitude=?, Description=?, Elevation=?, Depth=?, DateDrilled=? WHERE DHID=?",
                (dh_name, latitude_f, longitude_f, description, elevation_f, depth_f, date_drilled,
                 self.current_collar_id))
            self.conn.commit()
            self.load_boreholes()
            self.statusBar().showMessage(f"Forage '{dh_name}' modifié avec succès")
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Erreur", "Un forage avec ce nom existe déjà.")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de la modification du forage: {e}")

    def delete_collar(self):
        """
        Delete a borehole from tblDHCollar and all its related entries.
        """
        selected_row = self.collar_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner un forage à supprimer.")
            return

        dh_name_to_delete = self.collar_table.item(selected_row, 1).text()
        confirm = QMessageBox.question(self, 'Confirmer la suppression',
                                       f'Êtes-vous sûr de vouloir supprimer le forage "{dh_name_to_delete}" et toutes ses données associées?',
                                       QMessageBox.Yes | QMessageBox.No)

        if confirm == QMessageBox.Yes:
            try:
                # Delete related entries first to respect foreign key constraints
                self.cursor.execute("DELETE FROM tblDHLithology WHERE Hole_ID=?", (dh_name_to_delete,))
                self.cursor.execute("DELETE FROM tblDHGeotech WHERE Hole_ID=?", (dh_name_to_delete,))
                self.cursor.execute("DELETE FROM tblDHSurv WHERE Hole_ID=?", (dh_name_to_delete,))
                self.cursor.execute("DELETE FROM tblDHStructureOrient WHERE Hole_ID=?", (dh_name_to_delete,))
                # Then delete the borehole entry
                self.cursor.execute("DELETE FROM tblDHCollar WHERE DHName=?", (dh_name_to_delete,))
                self.conn.commit()
                QMessageBox.information(self, "Succès", "Forage et données associées supprimés avec succès.")
                self.load_boreholes()
                self.clear_forms()
                self.statusBar().showMessage(f"Forage '{dh_name_to_delete}' supprimé")
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Erreur de base de données", f"Échec de la suppression: {e}")

    def add_lithology(self):
        """
        Add a new lithology entry to tblDHLithology, linked to the current borehole.
        """
        selected_row = self.collar_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez d'abord sélectionner un forage.")
            return

        hole_id = self.collar_table.item(selected_row, 1).text()
        dataset = self.litho_dataset_input.text().strip()
        litho1_code = self.litho1_combo.currentData()
        color_code = self.color_combo.currentData()
        description = self.litho_description_input.toPlainText().strip()

        try:
            mfrom_text = self.litho_mfrom_input.text().strip()
            mfrom = float(mfrom_text)
            mto_text = self.litho_mto_input.text().strip()
            mto = float(mto_text) if mto_text != "" else None
        except (ValueError, TypeError):
            QMessageBox.warning(self, "Erreur de saisie",
                                "Veuillez entrer des valeurs numériques valides pour 'De' et 'À'.")
            return

        if dataset == "" or litho1_code is None or mfrom_text == "":
            QMessageBox.warning(self, "Erreur de saisie", "DataSet, 'De' et Lithologie sont obligatoires.")
            return

        try:
            self.cursor.execute(
                "INSERT INTO tblDHLithology (DataSet, Hole_ID, mFrom, mTo, Litho1, ColorCode, Description) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (dataset, hole_id, mfrom, mto, litho1_code, color_code, description))
            self.conn.commit()
            self.load_lithology(hole_id)
            self.litho_dataset_input.clear()
            self.litho_mfrom_input.clear()
            self.litho_mto_input.clear()
            self.litho_description_input.clear()
            self.statusBar().showMessage("Lithologie ajoutée avec succès")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de l'ajout de la lithologie: {e}")

    def update_lithology(self):
        """
        Update an existing lithology entry in tblDHLithology.
        """
        selected_row = self.lithology_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner une entrée à modifier.")
            return

        # Original key values from the selected table row
        orig_dataset = self.lithology_table.item(selected_row, 0).text()
        orig_hole_id = self.lithology_table.item(selected_row, 1).text()
        orig_mfrom = self.lithology_table.item(selected_row, 2).text()

        # New values from form
        dataset = self.litho_dataset_input.text().strip() or orig_dataset
        litho1_code = self.litho1_combo.currentData()
        color_code = self.color_combo.currentData()
        description = self.litho_description_input.toPlainText().strip()

        # If mFrom is empty, keep original; else parse
        mfrom_text = self.litho_mfrom_input.text().strip()
        try:
            mfrom = float(mfrom_text) if mfrom_text != "" else float(orig_mfrom)
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "'De (m)' doit être numérique.")
            return

        mto_text = self.litho_mto_input.text().strip()
        try:
            mto = float(mto_text) if mto_text != "" else None
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "'À (m)' doit être numérique.")
            return

        if dataset == "" or litho1_code is None:
            QMessageBox.warning(self, "Erreur de saisie", "DataSet et Lithologie sont obligatoires.")
            return

        try:
            # Because (DataSet, Hole_ID, mFrom) is PRIMARY KEY, we update by original key
            self.cursor.execute(
                "UPDATE tblDHLithology SET DataSet=?, Hole_ID=?, mFrom=?, mTo=?, Litho1=?, ColorCode=?, Description=? WHERE DataSet=? AND Hole_ID=? AND mFrom=?",
                (dataset, orig_hole_id, mfrom, mto, litho1_code, color_code, description,
                 orig_dataset, orig_hole_id, orig_mfrom))
            self.conn.commit()
            self.load_lithology(orig_hole_id)
            self.statusBar().showMessage("Entrée de lithologie modifiée")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de la modification: {e}")

    def delete_lithology(self):
        """
        Delete a selected lithology entry from tblDHLithology.
        """
        selected_row = self.lithology_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise",
                                "Veuillez sélectionner une entrée de lithologie à supprimer.")
            return

        confirm = QMessageBox.question(self, 'Confirmer la suppression',
                                       'Êtes-vous sûr de vouloir supprimer cette entrée de lithologie?',
                                       QMessageBox.Yes | QMessageBox.No)

        if confirm == QMessageBox.Yes:
            try:
                dataset = self.lithology_table.item(selected_row, 0).text()
                hole_id = self.lithology_table.item(selected_row, 1).text()
                mfrom = self.lithology_table.item(selected_row, 2).text()
                self.cursor.execute("DELETE FROM tblDHLithology WHERE DataSet=? AND Hole_ID=? AND mFrom=?",
                                    (dataset, hole_id, mfrom))
                self.conn.commit()
                self.load_lithology(hole_id)
                self.statusBar().showMessage("Entrée de lithologie supprimée")
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Erreur de base de données", f"Échec de la suppression: {e}")

    def add_geotech_data(self):
        """
        Add a new geotechnical entry to tblDHGeotech.
        """
        selected_row = self.collar_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez d'abord sélectionner un forage.")
            return

        hole_id = self.collar_table.item(selected_row, 1).text()
        dataset = self.geotech_dataset_input.text().strip()
        test_type = self.test_type_input.text().strip()
        test_unit = self.test_unit_input.text().strip()
        notes = self.geotech_notes_input.toPlainText().strip()

        try:
            mfrom_text = self.geotech_mfrom_input.text().strip()
            mfrom = float(mfrom_text)
            test_value_text = self.test_value_input.text().strip()
            test_value = float(test_value_text) if test_value_text != "" else None
        except (ValueError, TypeError):
            QMessageBox.warning(self, "Erreur de saisie",
                                "Veuillez entrer des valeurs numériques valides pour 'Profondeur' et 'Valeur'.")
            return

        if dataset == "" or mfrom_text == "" or test_type == "":
            QMessageBox.warning(self, "Erreur de saisie",
                                "DataSet, Profondeur et le type de test sont obligatoires.")
            return

        try:
            self.cursor.execute(
                "INSERT INTO tblDHGeotech (DataSet, Hole_ID, mFrom, TestType, TestValue, TestUnit, Notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (dataset, hole_id, mfrom, test_type, test_value, test_unit, notes))
            self.conn.commit()
            self.load_geotech_data(hole_id)
            self.geotech_dataset_input.clear()
            self.geotech_mfrom_input.clear()
            self.test_type_input.clear()
            self.test_value_input.clear()
            self.test_unit_input.clear()
            self.geotech_notes_input.clear()
            self.statusBar().showMessage("Donnée géotechnique ajoutée avec succès")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de l'ajout de la donnée géotechnique: {e}")

    def update_geotech_data(self):
        """
        Update an existing geotechnical entry in tblDHGeotech.
        """
        selected_row = self.geotech_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner une entrée à modifier.")
            return

        orig_dataset = self.geotech_table.item(selected_row, 0).text()
        orig_hole_id = self.geotech_table.item(selected_row, 1).text()
        orig_mfrom = self.geotech_table.item(selected_row, 2).text()

        dataset = self.geotech_dataset_input.text().strip() or orig_dataset
        test_type = self.test_type_input.text().strip() or self.geotech_table.item(selected_row, 3).text()
        test_unit = self.test_unit_input.text().strip() or self.geotech_table.item(selected_row, 5).text()
        notes = self.geotech_notes_input.toPlainText().strip() or self.geotech_table.item(selected_row, 6).text()

        mfrom_text = self.geotech_mfrom_input.text().strip()
        try:
            mfrom = float(mfrom_text) if mfrom_text != "" else float(orig_mfrom)
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Profondeur doit être numérique.")
            return

        test_value_text = self.test_value_input.text().strip()
        try:
            test_value = float(test_value_text) if test_value_text != "" else None
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Valeur doit être numérique.")
            return

        if dataset == "" or test_type == "":
            QMessageBox.warning(self, "Erreur de saisie", "DataSet et Type de Test sont obligatoires.")
            return

        try:
            self.cursor.execute(
                "UPDATE tblDHGeotech SET DataSet=?, Hole_ID=?, mFrom=?, TestType=?, TestValue=?, TestUnit=?, Notes=? WHERE DataSet=? AND Hole_ID=? AND mFrom=?",
                (dataset, orig_hole_id, mfrom, test_type, test_value, test_unit, notes,
                 orig_dataset, orig_hole_id, orig_mfrom))
            self.conn.commit()
            self.load_geotech_data(orig_hole_id)
            self.statusBar().showMessage("Entrée géotechnique modifiée")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de la modification: {e}")

    def delete_geotech_data(self):
        """
        Delete a selected geotechnical entry from tblDHGeotech.
        """
        selected_row = self.geotech_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner une entrée à supprimer.")
            return

        confirm = QMessageBox.question(self, 'Confirmer la suppression',
                                       'Êtes-vous sûr de vouloir supprimer cette entrée géotechnique?',
                                       QMessageBox.Yes | QMessageBox.No)

        if confirm == QMessageBox.Yes:
            try:
                dataset = self.geotech_table.item(selected_row, 0).text()
                hole_id = self.geotech_table.item(selected_row, 1).text()
                mfrom = self.geotech_table.item(selected_row, 2).text()
                self.cursor.execute("DELETE FROM tblDHGeotech WHERE DataSet=? AND Hole_ID=? AND mFrom=?",
                                    (dataset, hole_id, mfrom))
                self.conn.commit()
                self.load_geotech_data(hole_id)
                self.statusBar().showMessage("Entrée géotechnique supprimée")
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Erreur de base de données", f"Échec de la suppression: {e}")

    def add_surv_data(self):
        """
        Add a new survey entry to tblDHSurv.
        """
        selected_row = self.collar_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez d'abord sélectionner un forage.")
            return

        hole_id = self.collar_table.item(selected_row, 1).text()
        dataset = self.surv_dataset_input.text().strip()
        method = self.surv_method_input.text().strip()

        try:
            depth_text = self.surv_depth_input.text().strip()
            depth = float(depth_text)
            incl_text = self.surv_inclination_input.text().strip()
            inclination = float(incl_text) if incl_text != "" else None
            az_text = self.surv_azimuth_input.text().strip()
            azimuth = float(az_text) if az_text != "" else None
        except (ValueError, TypeError):
            QMessageBox.warning(self, "Erreur de saisie", "Veuillez entrer des valeurs numériques valides.")
            return

        if dataset == "" or depth_text == "":
            QMessageBox.warning(self, "Erreur de saisie", "DataSet et Profondeur sont obligatoires.")
            return

        try:
            self.cursor.execute(
                "INSERT INTO tblDHSurv (DataSet, Hole_ID, Depth, Inclination, Azimuth, DHSurvey_Method) VALUES (?, ?, ?, ?, ?, ?)",
                (dataset, hole_id, depth, inclination, azimuth, method))
            self.conn.commit()
            self.load_surv_data(hole_id)
            self.surv_dataset_input.clear()
            self.surv_depth_input.clear()
            self.surv_inclination_input.clear()
            self.surv_azimuth_input.clear()
            self.surv_method_input.clear()
            self.statusBar().showMessage("Donnée de levé ajoutée avec succès")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de l'ajout du levé: {e}")

    def update_surv_data(self):
        """
        Update an existing survey entry in tblDHSurv.
        """
        selected_row = self.surv_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner une entrée à modifier.")
            return

        orig_dataset = self.surv_table.item(selected_row, 0).text()
        orig_hole_id = self.surv_table.item(selected_row, 1).text()
        orig_depth = self.surv_table.item(selected_row, 2).text()

        dataset = self.surv_dataset_input.text().strip() or orig_dataset
        method = self.surv_method_input.text().strip() or self.surv_table.item(selected_row, 5).text()

        depth_text = self.surv_depth_input.text().strip()
        try:
            depth = float(depth_text) if depth_text != "" else float(orig_depth)
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Profondeur doit être numérique.")
            return

        incl_text = self.surv_inclination_input.text().strip()
        try:
            inclination = float(incl_text) if incl_text != "" else None
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Inclinaison doit être numérique.")
            return

        az_text = self.surv_azimuth_input.text().strip()
        try:
            azimuth = float(az_text) if az_text != "" else None
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Azimut doit être numérique.")
            return

        try:
            self.cursor.execute(
                "UPDATE tblDHSurv SET DataSet=?, Hole_ID=?, Depth=?, Inclination=?, Azimuth=?, DHSurvey_Method=? WHERE DataSet=? AND Hole_ID=? AND Depth=?",
                (dataset, orig_hole_id, depth, inclination, azimuth, method,
                 orig_dataset, orig_hole_id, orig_depth))
            self.conn.commit()
            self.load_surv_data(orig_hole_id)
            self.statusBar().showMessage("Entrée de levé modifiée")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de la modification: {e}")

    def delete_surv_data(self):
        """
        Delete a selected survey entry from tblDHSurv.
        """
        selected_row = self.surv_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner une entrée à supprimer.")
            return

        confirm = QMessageBox.question(self, 'Confirmer la suppression',
                                       'Êtes-vous sûr de vouloir supprimer cette entrée de levé?',
                                       QMessageBox.Yes | QMessageBox.No)

        if confirm == QMessageBox.Yes:
            try:
                dataset = self.surv_table.item(selected_row, 0).text()
                hole_id = self.surv_table.item(selected_row, 1).text()
                depth = self.surv_table.item(selected_row, 2).text()
                self.cursor.execute("DELETE FROM tblDHSurv WHERE DataSet=? AND Hole_ID=? AND Depth=?",
                                    (dataset, hole_id, depth))
                self.conn.commit()
                self.load_surv_data(hole_id)
                self.statusBar().showMessage("Entrée de levé supprimée")
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Erreur de base de données", f"Échec de la suppression: {e}")

    def add_structure_data(self):
        """
        Add a new structural orientation entry to tblDHStructureOrient.
        """
        selected_row = self.collar_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez d'abord sélectionner un forage.")
            return

        hole_id = self.collar_table.item(selected_row, 1).text()
        dataset = self.struct_dataset_input.text().strip()
        struct_type_code = self.struct_type_combo.currentData()
        min1_code = self.struct_min1_combo.currentData()
        min2_code = self.struct_min2_combo.currentData()
        notes = self.struct_notes_input.toPlainText().strip()

        try:
            depth_text = self.struct_depth_input.text().strip()
            depth = float(depth_text)
            dip_text = self.struct_dip_input.text().strip()
            dip = float(dip_text) if dip_text != "" else None
            dip_dir_text = self.struct_dip_dir_input.text().strip()
            dip_dir = float(dip_dir_text) if dip_dir_text != "" else None
        except (ValueError, TypeError):
            QMessageBox.warning(self, "Erreur de saisie", "Veuillez entrer des valeurs numériques valides.")
            return

        if dataset == "" or depth_text == "" or struct_type_code is None:
            QMessageBox.warning(self, "Erreur de saisie", "DataSet, Profondeur et Type de Structure sont obligatoires.")
            return

        try:
            self.cursor.execute(
                "INSERT INTO tblDHStructureOrient (DataSet, Hole_ID, Depth, Structure_Type, Dip, Dip_Direction, Min1, Min2, Notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (dataset, hole_id, depth, struct_type_code, dip, dip_dir, min1_code, min2_code, notes))
            self.conn.commit()
            self.load_structure_data(hole_id)
            self.struct_dataset_input.clear()
            self.struct_depth_input.clear()
            self.struct_dip_input.clear()
            self.struct_dip_dir_input.clear()
            self.struct_notes_input.clear()
            self.statusBar().showMessage("Donnée structurelle ajoutée avec succès")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de l'ajout de la structure: {e}")

    def update_structure_data(self):
        """
        Update an existing structural orientation entry in tblDHStructureOrient.
        """
        selected_row = self.structure_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner une entrée à modifier.")
            return

        orig_dataset = self.structure_table.item(selected_row, 0).text()
        orig_hole_id = self.structure_table.item(selected_row, 1).text()
        orig_depth = self.structure_table.item(selected_row, 2).text()
        orig_type = self.structure_table.item(selected_row, 3).text()

        dataset = self.struct_dataset_input.text().strip() or orig_dataset
        struct_type_code = self.struct_type_combo.currentData() or orig_type
        min1_code = self.struct_min1_combo.currentData()
        min2_code = self.struct_min2_combo.currentData()
        notes = self.struct_notes_input.toPlainText().strip() or self.structure_table.item(selected_row, 8).text()

        depth_text = self.struct_depth_input.text().strip()
        try:
            depth = float(depth_text) if depth_text != "" else float(orig_depth)
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Profondeur doit être numérique.")
            return

        dip_text = self.struct_dip_input.text().strip()
        try:
            dip = float(dip_text) if dip_text != "" else None
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Plongement doit être numérique.")
            return

        dip_dir_text = self.struct_dip_dir_input.text().strip()
        try:
            dip_dir = float(dip_dir_text) if dip_dir_text != "" else None
        except ValueError:
            QMessageBox.warning(self, "Erreur de saisie", "Direction du Plongement doit être numérique.")
            return

        try:
            self.cursor.execute(
                "UPDATE tblDHStructureOrient SET DataSet=?, Hole_ID=?, Depth=?, Structure_Type=?, Dip=?, Dip_Direction=?, Min1=?, Min2=?, Notes=? WHERE DataSet=? AND Hole_ID=? AND Depth=? AND Structure_Type=?",
                (dataset, orig_hole_id, depth, struct_type_code, dip, dip_dir, min1_code, min2_code, notes,
                 orig_dataset, orig_hole_id, orig_depth, orig_type))
            self.conn.commit()
            self.load_structure_data(orig_hole_id)
            self.statusBar().showMessage("Entrée structurelle modifiée")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Erreur de base de données", f"Échec de la modification: {e}")

    def delete_structure_data(self):
        """
        Delete a selected structural orientation entry from tblDHStructureOrient.
        """
        selected_row = self.structure_table.currentRow()
        if selected_row < 0:
            QMessageBox.warning(self, "Sélection requise", "Veuillez sélectionner une entrée à supprimer.")
            return

        confirm = QMessageBox.question(self, 'Confirmer la suppression',
                                       'Êtes-vous sûr de vouloir supprimer cette entrée de structure?',
                                       QMessageBox.Yes | QMessageBox.No)

        if confirm == QMessageBox.Yes:
            try:
                dataset = self.structure_table.item(selected_row, 0).text()
                hole_id = self.structure_table.item(selected_row, 1).text()
                depth = self.structure_table.item(selected_row, 2).text()
                struct_type = self.structure_table.item(selected_row, 3).text()
                self.cursor.execute(
                    "DELETE FROM tblDHStructureOrient WHERE DataSet=? AND Hole_ID=? AND Depth=? AND Structure_Type=?",
                    (dataset, hole_id, depth, struct_type))
                self.conn.commit()
                self.load_structure_data(hole_id)
                self.statusBar().showMessage("Entrée structurelle supprimée")
            except sqlite3.Error as e:
                QMessageBox.critical(self, "Erreur de base de données", f"Échec de la suppression: {e}")

    def export_data(self):
        """
        Export all database tables to a single Excel file with separate sheets.
        """
        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Exporter les données", "geology_export.xlsx", "Excel Files (*.xlsx)"
            )

            if not file_path:
                return

            # Get a list of all table names
            self.cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
            tables = self.cursor.fetchall()

            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                for table_name in tables:
                    table_name = table_name[0]
                    # Read the table into a pandas DataFrame
                    df = pd.read_sql_query(f"SELECT * FROM {table_name}", self.conn)
                    # Write the DataFrame to a sheet in the Excel file
                    df.to_excel(writer, sheet_name=table_name, index=False)

            QMessageBox.information(self, "Exportation réussie",
                                    f"Toutes les tables ont été exportées dans le fichier '{file_path}'.")
            self.statusBar().showMessage("Données exportées avec succès")
        except Exception as e:
            QMessageBox.critical(self, "Erreur d'exportation", f"Échec de l'exportation des données: {e}")

    def import_data(self):
        """
        Import data from Excel file into the database.
        """
        try:
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Importer des données", "", "Excel Files (*.xlsx *.xls)"
            )

            if not file_path:
                return

            # Show progress
            self.progress_bar.setVisible(True)
            self.progress_bar.setValue(0)

            # Read Excel file
            excel_file = pd.ExcelFile(file_path)
            sheets = excel_file.sheet_names

            # Process each sheet
            for i, sheet in enumerate(sheets):
                self.progress_bar.setValue(int((i / len(sheets)) * 100))
                QApplication.processEvents()  # Keep UI responsive

                try:
                    df = pd.read_excel(file_path, sheet_name=sheet)

                    # Skip empty sheets
                    if df.empty:
                        continue

                    # Import data to corresponding table
                    if sheet in ['tblDHCollar', 'tblLIBLithCode', 'tblLIBColourCode',
                                 'tblDHLithology', 'tblDHGeotech', 'tblDHSurv',
                                 'tblLIBMinCode', 'tblLIBStructType', 'tblDHStructureOrient']:

                        # Replace NaN values with None
                        df = df.where(pd.notnull(df), None)

                        # Import data
                        for _, row in df.iterrows():
                            columns = ', '.join(row.index)
                            placeholders = ', '.join(['?' for _ in row])
                            values = tuple(row.values)

                            # Use INSERT OR REPLACE to handle duplicates
                            self.cursor.execute(
                                f"INSERT OR REPLACE INTO {sheet} ({columns}) VALUES ({placeholders})",
                                values
                            )

                except Exception as e:
                    self.statusBar().showMessage(f"Erreur lors de l'importation de la feuille {sheet}: {str(e)}")

            self.conn.commit()
            self.progress_bar.setValue(100)
            QMessageBox.information(self, "Importation réussie", "Données importées avec succès.")
            self.load_boreholes()
            self.load_lookup_tables()
            self.statusBar().showMessage("Données importées avec succès")

        except Exception as e:
            QMessageBox.critical(self, "Erreur d'importation", f"Échec de l'importation des données: {e}")
        finally:
            self.progress_bar.setVisible(False)

    def generate_report(self):
        """
        Generate a comprehensive report of the geological data.
        """
        try:
            # Get basic statistics
            self.cursor.execute("SELECT COUNT(*) FROM tblDHCollar")
            borehole_count = self.cursor.fetchone()[0]

            self.cursor.execute("SELECT COUNT(*) FROM tblDHLithology")
            lithology_count = self.cursor.fetchone()[0]

            self.cursor.execute("SELECT COUNT(*) FROM tblDHGeotech")
            geotech_count = self.cursor.fetchone()[0]

            self.cursor.execute("SELECT COUNT(*) FROM tblDHSurv")
            survey_count = self.cursor.fetchone()[0]

            self.cursor.execute("SELECT COUNT(*) FROM tblDHStructureOrient")
            structure_count = self.cursor.fetchone()[0]

            # Create a simple text report
            report = f"""
            RAPPORT GÉOLOGIQUE - GeoTracker
            ================================

            Statistiques générales:
            - Forages: {borehole_count}
            - Entrées de lithologie: {lithology_count}
            - Tests géotechniques: {geotech_count}
            - Points de levé: {survey_count}
            - Structures: {structure_count}

            Détails par forage:
            """

            # Add details for each borehole
            self.cursor.execute("""
                SELECT DHName, Latitude, Longitude, Description, Depth, DateDrilled 
                FROM tblDHCollar ORDER BY DHName
            """)

            boreholes = self.cursor.fetchall()
            for bh in boreholes:
                name, lat, lng, desc, depth, date = bh
                report += f"\n- {name}: Lat {lat}, Lng {lng}"
                if depth is not None:
                    report += f", Profondeur: {depth}m"
                if date:
                    report += f", Foré le: {date}"
                if desc:
                    report += f", Description: {desc}"

            # Show report in a dialog
            report_dialog = QDialog(self)
            report_dialog.setWindowTitle("Rapport Géologique")
            report_dialog.setMinimumSize(600, 400)

            layout = QVBoxLayout(report_dialog)
            text_edit = QTextEdit()
            text_edit.setPlainText(report)
            layout.addWidget(text_edit)

            button_box = QDialogButtonBox(QDialogButtonBox.Ok)
            button_box.accepted.connect(report_dialog.accept)
            layout.addWidget(button_box)

            report_dialog.exec_()

            self.statusBar().showMessage("Rapport généré avec succès")

        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la génération du rapport: {e}")

    def create_map(self):
        """
        Generate a folium map with all boreholes and a popup showing a JOINed view of data.
        """
        try:
            # We JOIN all tables to get a comprehensive view for the map popups
            query = """
            SELECT
                T1.DHID, T1.DHName, T1.Latitude, T1.Longitude, T1.Description, T1.Depth,
                GROUP_CONCAT(DISTINCT T2.Litho1 || ' (' || T2.mFrom || '-' || T2.mTo || 'm)', '; ') AS Lithologies,
                GROUP_CONCAT(DISTINCT T3.TestType || ' (' || T3.TestValue || ' ' || T3.TestUnit || ')', '; ') AS Geotech_Tests,
                GROUP_CONCAT(DISTINCT T5.Structure_Type || ' @ ' || T5.Depth || 'm', '; ') AS Structures
            FROM tblDHCollar T1
            LEFT JOIN tblDHLithology T2 ON T1.DHName = T2.Hole_ID
            LEFT JOIN tblDHGeotech T3 ON T1.DHName = T3.Hole_ID
            LEFT JOIN tblDHStructureOrient T5 ON T1.DHName = T5.Hole_ID
            GROUP BY T1.DHID, T1.DHName, T1.Latitude, T1.Longitude, T1.Description, T1.Depth;
            """

            self.cursor.execute(query)
            rows = self.cursor.fetchall()

            if not rows:
                # Create a default map centered on France
                m = folium.Map(location=[46.603354, 1.888334], zoom_start=6)
            else:
                # Use the first borehole as center
                first_row = rows[0]
                m = folium.Map(location=[first_row[2], first_row[3]], zoom_start=10)

                for row in rows:
                    dh_id, dh_name, lat, lng, desc, depth, lithologies, geotech_tests, structures = row

                    # Build the popup HTML
                    popup_html = f"<h4>{dh_name}</h4>"
                    popup_html += f"<p><b>Coordonnées:</b> {lat:.6f}, {lng:.6f}</p>"
                    if depth is not None:
                        popup_html += f"<p><b>Profondeur:</b> {depth}m</p>"
                    if desc:
                        popup_html += f"<p><b>Description:</b> {desc}</p>"

                    # Lithology details
                    if lithologies:
                        popup_html += f"<h5>Lithologies:</h5><p>{lithologies}</p>"

                    # Geotechnical details
                    if geotech_tests:
                        popup_html += f"<h5>Tests Géotechniques:</h5><p>{geotech_tests}</p>"

                    # Structural details
                    if structures:
                        popup_html += f"<h5>Structures:</h5><p>{structures}</p>"

                    # Add a button to focus on this borehole
                    popup_html += f"""<button onclick=\"focusOnBorehole({lat}, {lng})\">Voir ce forage</button>"""
                    popup_html += """
                    <script>
                        function focusOnBorehole(lat, lng) {
                            window.parent.map.setView([lat, lng], 15);
                        }
                    </script>
                    """

                    folium.Marker(
                        location=[lat, lng],
                        popup=folium.Popup(popup_html, max_width=500),
                        tooltip=dh_name,
                        icon=folium.Icon(color='blue', icon='info-sign')
                    ).add_to(m)

            m.save(self.map_file)
            self.map_view.setUrl(QUrl.fromLocalFile(os.path.abspath(self.map_file)))

        except Exception as e:
            self.statusBar().showMessage(f"Erreur lors de la création de la carte: {str(e)}")

    def closeEvent(self, event):
        """
        Ferme la connexion à la base de données et supprime les fichiers temporaires.
        """
        if self.conn:
            self.conn.close()
        if os.path.exists(self.map_file):
            try:
                os.remove(self.map_file)
            except:
                pass  # Ignore errors when deleting temporary files
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)

    # Set application style
    app.setStyle('Fusion')

    window = GeoTrackerApp()
    window.show()
    sys.exit(app.exec_())