import flet as ft

import mysql.connector

from mysql.connector import Error

from datetime import datetime

import hashlib

import secrets

import traceback

import sys

from decimal import Decimal



# Configuration MySQL

DB_CONFIG = {

    'host': 'localhost',

    'user': 'root',

    'password': '',  # Modifiez selon votre config

    'database': 'bank_system'

}



class Database:

    def __init__(self):

        self.connection = None

    

    def connect(self):

        try:

            self.connection = mysql.connector.connect(**DB_CONFIG)

            return self.connection

        except Error as e:

            print(f"ERREUR CONNEXION MYSQL: {e}")

            return None

    

    def init_database(self):

        try:

            config = DB_CONFIG.copy()

            config.pop('database', None)

            conn = mysql.connector.connect(**config)

            cursor = conn.cursor()

            

            cursor.execute("CREATE DATABASE IF NOT EXISTS bank_system")

            cursor.execute("USE bank_system")

            

            cursor.execute("""

                CREATE TABLE IF NOT EXISTS users (

                    id INT AUTO_INCREMENT PRIMARY KEY,

                    username VARCHAR(50) UNIQUE NOT NULL,

                    password_hash VARCHAR(255) NOT NULL,

                    email VARCHAR(100) UNIQUE NOT NULL,

                    full_name VARCHAR(100) NOT NULL,

                    phone VARCHAR(20),

                    address TEXT,

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    is_active BOOLEAN DEFAULT TRUE,

                    is_admin BOOLEAN DEFAULT FALSE

                )

            """)

            

            cursor.execute("""

                CREATE TABLE IF NOT EXISTS accounts (

                    id INT AUTO_INCREMENT PRIMARY KEY,

                    user_id INT NOT NULL,

                    account_number VARCHAR(20) UNIQUE NOT NULL,

                    account_type ENUM('courant', 'epargne', 'entreprise') DEFAULT 'courant',

                    balance DECIMAL(15, 2) DEFAULT 0.00,

                    currency VARCHAR(3) DEFAULT 'USD',

                    status ENUM('actif', 'bloque', 'ferme') DEFAULT 'actif',

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE

                )

            """)

            

            cursor.execute("""

                CREATE TABLE IF NOT EXISTS transactions (

                    id INT AUTO_INCREMENT PRIMARY KEY,

                    account_id INT NOT NULL,

                    transaction_type ENUM('depot', 'retrait', 'virement', 'paiement') NOT NULL,

                    amount DECIMAL(15, 2) NOT NULL,

                    description TEXT,

                    recipient_account VARCHAR(20),

                    balance_after DECIMAL(15, 2) NOT NULL,

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE

                )

            """)

            

            cursor.execute("""

                CREATE TABLE IF NOT EXISTS beneficiaries (

                    id INT AUTO_INCREMENT PRIMARY KEY,

                    user_id INT NOT NULL,

                    name VARCHAR(100) NOT NULL,

                    account_number VARCHAR(20) NOT NULL,

                    bank_name VARCHAR(100),

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE

                )

            """)

            

            admin_pass = hashlib.sha256("admin123".encode()).hexdigest()

            cursor.execute("""

                INSERT IGNORE INTO users (username, password_hash, email, full_name, is_admin)

                VALUES ('admin', %s, 'admin@bank.com', 'Administrateur', TRUE)

            """, (admin_pass,))

            

            conn.commit()

            cursor.close()

            conn.close()

            print("BASE DE DONNÉES INITIALISÉE AVEC SUCCÈS")

            return True

            

        except Error as e:

            print(f"ERREUR INITIALISATION DB: {e}")

            return False



    def execute_query(self, query, params=None, fetch=False):

        conn = self.connect()

        if not conn:

            print("ERREUR: Pas de connexion à la base de données")

            return None

        

        try:

            cursor = conn.cursor(dictionary=True)

            print(f"EXECUTION REQUÊTE: {query[:50]}...")

            cursor.execute(query, params or ())

            

            if fetch:

                result = cursor.fetchall()

                print(f"RÉSULTAT: {len(result)} lignes")

            else:

                conn.commit()

                result = cursor.lastrowid

                print(f"ID INSÉRÉ: {result}")

            

            cursor.close()

            conn.close()

            return result

        except Error as e:

            print(f"ERREUR REQUÊTE SQL: {e}")

            return None



class BankApp:

    def __init__(self):

        print("INITIALISATION APP...")

        self.db = Database()

        init_result = self.db.init_database()

        print(f"INIT DB: {init_result}")

        self.current_user = None

        self.current_account = None

        self.dialog = None

        # Devise par défaut

        self.currency_symbol = "$"

        self.currency_code = "USD"

        

    def main(self, page: ft.Page):

        print("DÉMARRAGE APP...")

        self.page = page

        self.page.title = "BankSystem Pro"

        self.page.theme_mode = ft.ThemeMode.LIGHT

        self.page.padding = 0

        self.page.window_width = 1200

        self.page.window_height = 800

        self.page.bgcolor = "#f0f2f5"

        

        self.show_login()

    

    def hash_password(self, password):

        return hashlib.sha256(password.encode()).hexdigest()

    

    def generate_account_number(self):

        return "US" + secrets.token_hex(4).upper() + str(datetime.now().year)[-2:]

    

    def show_snackbar(self, message, color):

        try:

            snack = ft.SnackBar(

                content=ft.Text(message, color="white"),

                bgcolor=color,

                action="Fermer"

            )

            self.page.overlay.append(snack)

            snack.open = True

            self.page.update()

            print(f"SNACKBAR AFFICHÉE: {message}")

        except Exception as e:

            print(f"ERREUR SNACKBAR: {e}")

    

    def copy_to_clipboard(self, text, label):

        """Copie le texte dans le presse-papiers et affiche une notification"""

        try:

            if hasattr(self.page, 'set_clipboard'):

                self.page.set_clipboard(text)

            elif hasattr(self.page, 'clipboard') and hasattr(self.page.clipboard, 'set_data'):

                self.page.clipboard.set_data(text)

            elif hasattr(self.page, 'window') and hasattr(self.page.window, 'set_clipboard'):

                self.page.window.set_clipboard(text)

            else:

                try:

                    import pyperclip

                    pyperclip.copy(text)

                except ImportError:

                    pass

            self.show_snackbar(f"✅ {label} copié : {text}", "green")

        except Exception as e:

            print(f"Erreur clipboard: {e}")

            self.show_snackbar(f"📋 {label} : {text} (copie manuelle)", "blue")

    

    def show_login(self):

        print("AFFICHAGE LOGIN...")

        self.page.controls.clear()

        self.page.appbar = None

        

        logo = ft.Text("🏦", size=80)

        title = ft.Text("BankSystem Pro", size=32, weight=ft.FontWeight.BOLD, color="#1a237e")

        subtitle = ft.Text("Votre banque en ligne sécurisée", size=16, color="#666")

        

        self.username_field = ft.TextField(

            label="Nom d'utilisateur",

            width=350,

            border_radius=10

        )

        

        self.password_field = ft.TextField(

            label="Mot de passe",

            password=True,

            can_reveal_password=True,

            width=350,

            border_radius=10

        )

        

        login_btn = ft.ElevatedButton(

            "Se connecter",

            width=350,

            height=50,

            style=ft.ButtonStyle(

                bgcolor="#1a237e",

                color="white",

                shape=ft.RoundedRectangleBorder(radius=10)

            ),

            on_click=self.handle_login

        )

        

        register_text = ft.Row([

            ft.Text("Pas encore de compte ?"),

            ft.TextButton("S'inscrire", on_click=lambda _: self.show_register())

        ], alignment=ft.MainAxisAlignment.CENTER)

        

        login_card = ft.Card(

            content=ft.Container(

                content=ft.Column([

                    logo,

                    title,

                    subtitle,

                    ft.Divider(height=20, color="transparent"),

                    self.username_field,

                    ft.Divider(height=10, color="transparent"),

                    self.password_field,

                    ft.Divider(height=20, color="transparent"),

                    login_btn,

                    register_text

                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),

                padding=40,

                width=450

            ),

            elevation=10,

            shadow_color="#1a237e"

        )

        

        self.page.add(

            ft.Container(

                content=login_card,

                expand=True

            )

        )

        self.page.update()

        print("LOGIN AFFICHÉ")

    

    def show_register(self):

        print("AFFICHAGE REGISTER...")

        self.page.controls.clear()

        self.page.appbar = None

        

        self.reg_username = ft.TextField(label="Nom d'utilisateur *", width=350)

        self.reg_fullname = ft.TextField(label="Nom complet *", width=350)

        self.reg_email = ft.TextField(label="Email *", width=350)

        self.reg_phone = ft.TextField(label="Téléphone", width=350)

        self.reg_address = ft.TextField(label="Adresse", width=350, multiline=True, min_lines=2)

        self.reg_password = ft.TextField(label="Mot de passe *", password=True, width=350)

        self.reg_confirm = ft.TextField(label="Confirmer le mot de passe *", password=True, width=350)

        

        def create_account_handler(e):

            print("\n" + "="*50)

            print("BOUTON 'CRÉER MON COMPTE' CLIQUÉ!")

            print("="*50)

            

            try:

                print("ÉTAPE 1: Récupération des valeurs...")

                username = self.reg_username.value

                fullname = self.reg_fullname.value

                email = self.reg_email.value

                password = self.reg_password.value

                confirm = self.reg_confirm.value

                phone = self.reg_phone.value or ""

                address = self.reg_address.value or ""

                

                print(f"  Username: '{username}'")

                print(f"  Fullname: '{fullname}'")

                print(f"  Email: '{email}'")

                print(f"  Password: {'*' * len(password) if password else 'VIDE'}")

                print(f"  Confirm: {'*' * len(confirm) if confirm else 'VIDE'}")

                

                print("ÉTAPE 2: Validation...")

                if not username or not username.strip():

                    print("  ERREUR: Username vide")

                    self.show_snackbar("Le nom d'utilisateur est obligatoire", "red")

                    return

                

                if not fullname or not fullname.strip():

                    print("  ERREUR: Fullname vide")

                    self.show_snackbar("Le nom complet est obligatoire", "red")

                    return

                    

                if not email or not email.strip():

                    print("  ERREUR: Email vide")

                    self.show_snackbar("L'email est obligatoire", "red")

                    return

                    

                if not password:

                    print("  ERREUR: Password vide")

                    self.show_snackbar("Le mot de passe est obligatoire", "red")

                    return

                    

                if not confirm:

                    print("  ERREUR: Confirm vide")

                    self.show_snackbar("La confirmation du mot de passe est obligatoire", "red")

                    return

                

                if password != confirm:

                    print("  ERREUR: Passwords ne correspondent pas")

                    self.show_snackbar("Les mots de passe ne correspondent pas", "red")

                    return

                

                if len(password) < 6:

                    print("  ERREUR: Password trop court")

                    self.show_snackbar("Le mot de passe doit contenir au moins 6 caractères", "red")

                    return

                

                print("  Validation OK")

                

                print("ÉTAPE 3: Vérification existence utilisateur...")

                existing = self.db.execute_query(

                    "SELECT id FROM users WHERE username = %s OR email = %s",

                    (username.strip(), email.strip()),

                    fetch=True

                )

                

                if existing:

                    print("  ERREUR: Utilisateur existe déjà")

                    self.show_snackbar("Nom d'utilisateur ou email déjà utilisé", "red")

                    return

                

                print("  Utilisateur non existant, OK")

                

                print("ÉTAPE 4: Création utilisateur...")

                password_hash = self.hash_password(password)

                print(f"  Hash généré: {password_hash[:20]}...")

                

                user_id = self.db.execute_query(

                    """INSERT INTO users (username, password_hash, email, full_name, phone, address) 

                       VALUES (%s, %s, %s, %s, %s, %s)""",

                    (username.strip(), password_hash, email.strip(), fullname.strip(), phone.strip(), address.strip())

                )

                

                print(f"  User ID retourné: {user_id}")

                

                if not user_id:

                    print("  ERREUR: user_id est None")

                    self.show_snackbar("Erreur lors de la création du compte", "red")

                    return

                

                print("ÉTAPE 5: Création compte bancaire...")

                account_num = self.generate_account_number()

                print(f"  Numéro de compte: {account_num}")

                

                result = self.db.execute_query(

                    "INSERT INTO accounts (user_id, account_number, account_type, currency) VALUES (%s, %s, 'courant', 'USD')",

                    (user_id, account_num)

                )

                

                print(f"  Résultat création compte: {result}")

                

                print("ÉTAPE 6: Succès!")

                self.show_snackbar("Compte créé avec succès ! Redirection...", "green")

                

                def redirect_to_login(e=None):

                    self.show_login()

                

                import threading

                timer = threading.Timer(1.5, redirect_to_login)

                timer.start()

                

            except Exception as ex:

                print(f"\nERREUR CRITIQUE: {ex}")

                print("TRACEBACK:")

                traceback.print_exc()

                self.show_snackbar(f"Erreur technique: {str(ex)}", "red")

            

            print("="*50 + "\n")

        

        register_btn = ft.ElevatedButton(

            "Créer mon compte",

            width=350,

            height=50,

            style=ft.ButtonStyle(

                bgcolor="#1a237e",

                color="white",

                shape=ft.RoundedRectangleBorder(radius=10)

            ),

            on_click=create_account_handler

        )

        

        back_btn = ft.TextButton("Retour à la connexion", on_click=lambda _: self.show_login())

        

        card = ft.Card(

            content=ft.Container(

                content=ft.Column([

                    ft.Text("Créer un compte", size=28, weight=ft.FontWeight.BOLD, color="#1a237e"),

                    ft.Divider(height=20, color="transparent"),

                    self.reg_username,

                    self.reg_fullname,

                    self.reg_email,

                    self.reg_phone,

                    self.reg_address,

                    self.reg_password,

                    self.reg_confirm,

                    ft.Divider(height=20, color="transparent"),

                    register_btn,

                    back_btn

                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, scroll=ft.ScrollMode.AUTO),

                padding=40,

                width=450

            ),

            elevation=10

        )

        

        self.page.add(

            ft.Container(

                content=card,

                expand=True

            )

        )

        self.page.update()

        print("REGISTER AFFICHÉ")

    

    def handle_login(self, e):

        print("TENTATIVE DE CONNEXION...")

        username = self.username_field.value

        password = self.hash_password(self.password_field.value)

        

        result = self.db.execute_query(

            "SELECT * FROM users WHERE username = %s AND password_hash = %s AND is_active = TRUE",

            (username, password),

            fetch=True

        )

        

        if result and len(result) > 0:

            print("CONNEXION RÉUSSIE")

            self.current_user = result[0]

            if self.current_user['is_admin']:

                self.show_admin_dashboard()

            else:

                self.load_user_account()

                self.show_dashboard()

        else:

            print("CONNEXION ÉCHOUÉE")

            self.show_snackbar("Identifiants incorrects", "red")

    

    def load_user_account(self):

        print("CHARGEMENT COMPTE...")

        accounts = self.db.execute_query(

            "SELECT * FROM accounts WHERE user_id = %s AND status = 'actif'",

            (self.current_user['id'],),

            fetch=True

        )

        if accounts:

            self.current_account = accounts[0]

            print(f"COMPTE CHARGÉ: {self.current_account['account_number']}")

    

    def show_dashboard(self):

        print("AFFICHAGE DASHBOARD...")

        self.page.controls.clear()

        

        self.popup_menu = ft.PopupMenuButton(

            items=[

                ft.PopupMenuItem(

                    content=ft.Text("Profil"),

                    on_click=self.show_profile

                ),

                ft.PopupMenuItem(

                    content=ft.Text("Déconnexion"),

                    on_click=self.logout

                ),

            ]

        )

        

        self.page.appbar = ft.AppBar(

            title=ft.Text("BankSystem Pro", color="white"),

            bgcolor="#1a237e",

            actions=[self.popup_menu]

        )

        

        self.nav_rail = ft.NavigationRail(

            selected_index=0,

            label_type=ft.NavigationRailLabelType.ALL,

            min_width=100,

            min_extended_width=200,

            group_alignment=-0.9,

            destinations=[

                ft.NavigationRailDestination(

                    icon=ft.Icon(ft.Icons.HOME),

                    selected_icon=ft.Icon(ft.Icons.HOME),

                    label="Tableau de bord"

                ),

                ft.NavigationRailDestination(

                    icon=ft.Icon(ft.Icons.PAYMENTS),

                    selected_icon=ft.Icon(ft.Icons.PAYMENTS),

                    label="Virements"

                ),

                ft.NavigationRailDestination(

                    icon=ft.Icon(ft.Icons.HISTORY),

                    selected_icon=ft.Icon(ft.Icons.HISTORY),

                    label="Historique"

                ),

                ft.NavigationRailDestination(

                    icon=ft.Icon(ft.Icons.ACCOUNT_BALANCE),

                    selected_icon=ft.Icon(ft.Icons.ACCOUNT_BALANCE),

                    label="Comptes"

                ),

                ft.NavigationRailDestination(

                    icon=ft.Icon(ft.Icons.PEOPLE),

                    selected_icon=ft.Icon(ft.Icons.PEOPLE),

                    label="Bénéficiaires"

                ),

                ft.NavigationRailDestination(

                    icon=ft.Icon(ft.Icons.LOGOUT),

                    selected_icon=ft.Icon(ft.Icons.LOGOUT),

                    label="Déconnexion"

                ),

            ],

            on_change=self.on_nav_change,

            bgcolor="white"

        )

        

        self.content_area = ft.Container(expand=True, padding=20)

        

        self.page.add(

            ft.Row([

                self.nav_rail,

                ft.VerticalDivider(width=1),

                self.content_area

            ], expand=True)

        )

        

        self.show_overview()

        

        self.page.update()

        print("DASHBOARD AFFICHÉ")

    

    def on_nav_change(self, e):

        index = e.control.selected_index

        if index == 0:

            self.show_overview()

        elif index == 1:

            self.show_transfers()

        elif index == 2:

            self.show_history()

        elif index == 3:

            self.show_accounts()

        elif index == 4:

            self.show_beneficiaries()

        elif index == 5:

            self.confirm_logout()

    

    def confirm_logout(self):

        """Affiche une boîte de dialogue de confirmation avant déconnexion"""

        def handle_confirm(e):

            self.close_dialog()

            self.logout()

        

        def handle_cancel(e):

            self.close_dialog()

            # Remettre la sélection sur le tableau de bord

            self.nav_rail.selected_index = 0

            if self.nav_rail.page:

                self.nav_rail.update()

        

        self.dialog = ft.AlertDialog(

            title=ft.Text("Confirmation", size=20, weight=ft.FontWeight.BOLD),

            content=ft.Text("Êtes-vous sûr de vouloir vous déconnecter ?", size=16),

            actions=[

                ft.TextButton("Annuler", on_click=handle_cancel),

                ft.ElevatedButton(

                    "Se déconnecter",

                    style=ft.ButtonStyle(bgcolor="#f44336", color="white"),

                    on_click=handle_confirm

                )

            ],

            actions_alignment=ft.MainAxisAlignment.END

        )

        self.page.overlay.append(self.dialog)

        self.dialog.open = True

        self.page.update()

    

    def show_overview(self):

        print("AFFICHAGE OVERVIEW...")

        

        # Récupérer le compte à jour depuis la base de données

        accounts = self.db.execute_query(

            "SELECT * FROM accounts WHERE id = %s",

            (self.current_account['id'],),

            fetch=True

        )

        

        if not accounts or len(accounts) == 0:

            self.show_snackbar("Erreur: Compte non trouvé", "red")

            return

            

        account = accounts[0]

        print(f"DEBUG - Numéro de compte récupéré: {account.get('account_number', 'NON TROUVÉ')}")

        

        # S'assurer que current_account est à jour

        self.current_account = account

        

        account_number = account.get('account_number', 'N/A')

        

        balance_card = ft.Card(

            content=ft.Container(

                content=ft.Column([

                    ft.Text("Solde disponible", size=16, color="#666"),

                    ft.Text(f"{self.currency_symbol}{float(account['balance']):,.2f}",

                           size=36, weight=ft.FontWeight.BOLD, color="#1a237e"),

                    ft.Divider(),

                    ft.Container(

                        bgcolor="#1a237e",

                        border_radius=10,

                        padding=15,

                        content=ft.Column([

                            ft.Text("NUMÉRO DE COMPTE", size=12, color="white", weight=ft.FontWeight.BOLD),

                            ft.Row([

                                ft.Text(account_number, size=18, color="white", weight=ft.FontWeight.BOLD),

                                ft.IconButton(

                                    icon=ft.Icons.COPY,

                                    icon_color="white",

                                    tooltip="Copier le numéro",

                                    on_click=lambda e, num=account_number: self.copy_to_clipboard(num, "Numéro de compte")

                                )

                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

                        ])

                    )

                ]),

                padding=30,

                width=400

            ),

            bgcolor="#e8eaf6"

        )

        

        actions = ft.Row([

            ft.ElevatedButton(

                "Déposer",

                style=ft.ButtonStyle(bgcolor="#4caf50", color="white"),

                on_click=lambda _: self.show_deposit_dialog()

            ),

            ft.ElevatedButton(

                "Retirer",

                style=ft.ButtonStyle(bgcolor="#f44336", color="white"),

                on_click=lambda _: self.show_withdraw_dialog()

            ),

            ft.ElevatedButton(

                "Virer",

                style=ft.ButtonStyle(bgcolor="#1a237e", color="white"),

                on_click=lambda _: self.show_transfer_dialog()

            )

        ], spacing=20)

        

        recent_transactions = self.db.execute_query(

            """SELECT t.*, a.account_number 

               FROM transactions t 

               JOIN accounts a ON t.account_id = a.id 

               WHERE a.user_id = %s 

               ORDER BY t.created_at DESC LIMIT 5""",

            (self.current_user['id'],),

            fetch=True

        )

        

        transactions_list = ft.ListView(spacing=10, height=300)

        if recent_transactions:

            for t in recent_transactions:

                color = "#4caf50" if t['transaction_type'] in ['depot', 'virement'] else "#f44336"

                sign = "+" if t['transaction_type'] in ['depot', 'virement'] else "-"

                

                transactions_list.controls.append(

                    ft.Card(

                        content=ft.ListTile(

                            title=ft.Text(t['description'] or t['transaction_type'].capitalize()),

                            subtitle=ft.Text(str(t['created_at'])),

                            trailing=ft.Text(

                                f"{sign}{self.currency_symbol}{float(t['amount']):,.2f}",

                                color=color,

                                weight=ft.FontWeight.BOLD

                            )

                        )

                    )

                )

        else:

            transactions_list.controls.append(

                ft.Container(

                    content=ft.Text("Aucune transaction récente", color="#999"),

                    expand=True

                )

            )

        

        self.content_area.content = ft.Column([

            ft.Text("Tableau de bord", size=28, weight=ft.FontWeight.BOLD),

            ft.Divider(),

            balance_card,

            ft.Divider(height=20, color="transparent"),

            actions,

            ft.Divider(height=30, color="transparent"),

            ft.Text("Transactions récentes", size=20, weight=ft.FontWeight.BOLD),

            transactions_list

        ], scroll=ft.ScrollMode.AUTO)

        

        if self.content_area.page:

            self.content_area.update()

        print("OVERVIEW AFFICHÉ")

    

    def show_transfers(self):

        # Récupérer les bénéficiaires

        beneficiaries = self.db.execute_query(

            "SELECT * FROM beneficiaries WHERE user_id = %s",

            (self.current_user['id'],),

            fetch=True

        )

        

        # Récupérer TOUS les comptes de l'utilisateur

        my_accounts = self.db.execute_query(

            "SELECT * FROM accounts WHERE user_id = %s",

            (self.current_user['id'],),

            fetch=True

        )

        

        print(f"DEBUG - Nombre de comptes trouvés: {len(my_accounts) if my_accounts else 0}")

        

        # Section Mes comptes

        my_accounts_list = ft.Column(spacing=10)

        if my_accounts:

            for acc in my_accounts:

                acc_num = acc.get('account_number', 'N/A')

                print(f"DEBUG - Affichage compte: {acc_num}")

                my_accounts_list.controls.append(

                    ft.Container(

                        bgcolor="#e3f2fd",

                        border_radius=10,

                        padding=15,

                        content=ft.Column([

                            ft.Row([

                                ft.Text(f"🏦 {acc['account_type'].upper()}", weight=ft.FontWeight.BOLD, size=14),

                                ft.Container(

                                    content=ft.Text(acc['status'].upper(), color="white", size=11),

                                    bgcolor="#4caf50" if acc['status'] == 'actif' else "#f44336",

                                    padding=ft.padding.symmetric(horizontal=8, vertical=4),

                                    border_radius=15

                                )

                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                            ft.Divider(height=5, color="transparent"),

                            ft.Text("NUMÉRO DE COMPTE:", size=11, color="#666"),

                            ft.Row([

                                ft.Text(acc_num, size=16, weight=ft.FontWeight.BOLD, color="#1a237e"),

                                ft.IconButton(

                                    icon=ft.Icons.COPY,

                                    icon_color="#1a237e",

                                    tooltip="Copier ce numéro",

                                    on_click=lambda e, num=acc_num: self.copy_to_clipboard(num, "Numéro de compte")

                                )

                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

                        ])

                    )

                )

        else:

            my_accounts_list.controls.append(ft.Text("Aucun compte trouvé", color="red"))

        

        # Section Bénéficiaires

        beneficiaries_list = ft.Column(spacing=10)

        if beneficiaries:

            for b in beneficiaries:

                b_num = b.get('account_number', 'N/A')

                beneficiaries_list.controls.append(

                    ft.Container(

                        bgcolor="#f5f5f5",

                        border_radius=10,

                        padding=15,

                        content=ft.Column([

                            ft.Text(f"👤 {b['name']}", weight=ft.FontWeight.BOLD, size=14),

                            ft.Text("NUMÉRO DE COMPTE:", size=11, color="#666"),

                            ft.Row([

                                ft.Text(b_num, size=16, weight=ft.FontWeight.BOLD, color="#1a237e"),

                                ft.IconButton(

                                    icon=ft.Icons.COPY,

                                    icon_color="#1a237e",

                                    tooltip="Copier ce numéro",

                                    on_click=lambda e, num=b_num: self.copy_to_clipboard(num, "Numéro de compte")

                                )

                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

                        ])

                    )

                )

        else:

            beneficiaries_list.controls.append(

                ft.Text("Aucun bénéficiaire enregistré", color="#999", italic=True)

            )

        

        self.content_area.content = ft.Column([

            ft.Text("Virements", size=28, weight=ft.FontWeight.BOLD),

            ft.Divider(),

            

            # Formulaire de virement

            ft.Card(

                content=ft.Container(

                    content=ft.Column([

                        ft.Text("💸 Nouveau virement", weight=ft.FontWeight.BOLD, size=18),

                        ft.Divider(),

                        self.build_transfer_form()

                    ]),

                    padding=20

                )

            ),

            

            ft.Divider(height=20, color="transparent"),

            

            # Mes comptes

            ft.Text("📋 MES NUMÉROS DE COMPTE", size=16, weight=ft.FontWeight.BOLD, color="#1a237e"),

            ft.Divider(),

            my_accounts_list,

            

            ft.Divider(height=20, color="transparent"),

            

            # Bénéficiaires

            ft.Text("👥 MES BÉNÉFICIAIRES", size=16, weight=ft.FontWeight.BOLD, color="#1a237e"),

            ft.Divider(),

            beneficiaries_list,

            

        ], scroll=ft.ScrollMode.AUTO)

        

        if self.content_area.page:

            self.content_area.update()

    

    def build_transfer_form(self):

        self.transfer_amount = ft.TextField(label=f"Montant ({self.currency_code})", width=400, prefix=ft.Text(f"{self.currency_symbol} "))

        self.transfer_recipient = ft.TextField(

            label="Numéro de compte destinataire", 

            width=400,

            hint_text="Collez le numéro ici (ex: US1234ABCD26)"

        )

        self.transfer_desc = ft.TextField(label="Motif du virement", width=400)

        

        return ft.Column([

            self.transfer_amount,

            self.transfer_recipient,

            self.transfer_desc,

            ft.ElevatedButton(

                "🔍 Vérifier le destinataire",

                width=400,

                height=50,

                style=ft.ButtonStyle(bgcolor="#ff9800", color="white"),

                on_click=self.verify_recipient

            )

        ], spacing=15)

    

    def verify_recipient(self, e):

        """Vérifie le destinataire et affiche son nom avant confirmation du virement"""

        try:

            recipient_acc = self.transfer_recipient.value

            if not recipient_acc:

                self.show_snackbar("❌ Veuillez saisir un numéro de compte destinataire", "red")

                return

            

            # Vérifier le montant

            try:

                amount = Decimal(self.transfer_amount.value)

                if amount <= 0:

                    self.show_snackbar("❌ Le montant doit être positif", "red")

                    return

            except:

                self.show_snackbar("❌ Montant invalide", "red")

                return

            

            # Rechercher le compte destinataire avec le nom du propriétaire

            recipient = self.db.execute_query(

                """SELECT a.id, a.account_number, a.balance, u.full_name, u.username, u.email 

                   FROM accounts a 

                   JOIN users u ON a.user_id = u.id 

                   WHERE a.account_number = %s AND a.status = 'actif'""",

                (recipient_acc,),

                fetch=True

            )

            

            if not recipient or len(recipient) == 0:

                self.show_snackbar(f"❌ Compte destinataire introuvable: {recipient_acc}", "red")

                return

            

            recipient_data = recipient[0]

            recipient_name = recipient_data['full_name']

            recipient_username = recipient_data['username']

            recipient_email = recipient_data['email']

            

            # Vérifier que ce n'est pas son propre compte

            if recipient_data['id'] == self.current_account['id']:

                self.show_snackbar("❌ Vous ne pouvez pas effectuer un virement vers votre propre compte", "red")

                return

            

            # Afficher la confirmation avec les détails du destinataire

            self.show_transfer_confirmation(recipient_data, amount)

            

        except Exception as ex:

            self.show_snackbar(f"❌ Erreur lors de la vérification: {str(ex)}", "red")

    

    def show_transfer_confirmation(self, recipient_data, amount):

        """Affiche une boîte de dialogue de confirmation avec les détails du destinataire"""

        recipient_name = recipient_data['full_name']

        recipient_acc = recipient_data['account_number']

        recipient_email = recipient_data['email']

        

        def confirm_transfer(e):

            self.close_dialog()

            self.execute_transfer(recipient_data['id'], amount, recipient_acc)

        

        def cancel_transfer(e):

            self.close_dialog()

        

        # Créer le contenu de la confirmation

        confirmation_content = ft.Column([

            ft.Container(

                bgcolor="#e8eaf6",

                border_radius=10,

                padding=20,

                content=ft.Column([

                    ft.Text("📋 RÉCAPITULATIF DU VIREMENT", size=16, weight=ft.FontWeight.BOLD, color="#1a237e"),

                    ft.Divider(),

                    ft.Row([

                        ft.Text("Montant:", weight=ft.FontWeight.BOLD),

                        ft.Text(f"{self.currency_symbol}{float(amount):,.2f}", size=18, weight=ft.FontWeight.BOLD, color="#1a237e")

                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                    ft.Divider(),

                    ft.Text("DESTINATAIRE", size=14, weight=ft.FontWeight.BOLD, color="#666"),

                    ft.Container(

                        bgcolor="white",

                        border_radius=8,

                        padding=15,

                        content=ft.Column([

                            ft.Row([

                                ft.Text("👤 Nom:", weight=ft.FontWeight.BOLD),

                                ft.Text(recipient_name, size=16)

                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                            ft.Row([

                                ft.Text("🏦 Compte:", weight=ft.FontWeight.BOLD),

                                ft.Text(recipient_acc, size=14, color="#1a237e")

                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                            ft.Row([

                                ft.Text("📧 Email:", weight=ft.FontWeight.BOLD),

                                ft.Text(recipient_email, size=14)

                            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                        ], spacing=10)

                    ),

                    ft.Divider(),

                    ft.Container(

                        bgcolor="#fff3e0",

                        border_radius=8,

                        padding=10,

                        content=ft.Row([

                            ft.Icon(ft.Icons.WARNING, color="#ff9800"),

                            ft.Text("Veuillez vérifier les informations avant de confirmer", color="#e65100", size=12)

                        ])

                    )

                ], spacing=10)

            )

        ])

        

        self.dialog = ft.AlertDialog(

            title=ft.Text("Confirmer le virement", size=20, weight=ft.FontWeight.BOLD),

            content=confirmation_content,

            actions=[

                ft.TextButton("Annuler", on_click=cancel_transfer),

                ft.ElevatedButton(

                    "✅ Confirmer le virement",

                    style=ft.ButtonStyle(bgcolor="#4caf50", color="white"),

                    on_click=confirm_transfer

                )

            ],

            actions_alignment=ft.MainAxisAlignment.END

        )

        self.page.overlay.append(self.dialog)

        self.dialog.open = True

        self.page.update()

    

    def execute_transfer(self, recipient_id, amount, recipient_acc):

        """Exécute le virement après confirmation"""

        try:

            # Vérifier le solde une dernière fois

            account = self.db.execute_query(

                "SELECT balance FROM accounts WHERE id = %s",

                (self.current_account['id'],),

                fetch=True

            )

            

            if not account or len(account) == 0:

                self.show_snackbar("❌ Erreur: Impossible de récupérer votre solde", "red")

                return

            

            current_balance = Decimal(str(account[0]['balance']))

            

            if current_balance < amount:

                self.show_snackbar("❌ Solde insuffisant", "red")

                return

            

            # Effectuer le virement

            new_balance = current_balance - amount

            

            self.db.execute_query(

                "UPDATE accounts SET balance = %s WHERE id = %s",

                (new_balance, self.current_account['id'])

            )

            

            self.db.execute_query(

                "UPDATE accounts SET balance = balance + %s WHERE id = %s",

                (amount, recipient_id)

            )

            

            self.db.execute_query(

                """INSERT INTO transactions (account_id, transaction_type, amount, description, recipient_account, balance_after)

                   VALUES (%s, 'virement', %s, %s, %s, %s)""",

                (self.current_account['id'], amount, self.transfer_desc.value, recipient_acc, new_balance)

            )

            

            self.show_snackbar(f"✅ Virement de {self.currency_symbol}{float(amount):.2f} effectué avec succès vers {recipient_acc}", "green")

            self.show_overview()

            

        except Exception as ex:

            self.show_snackbar(f"❌ Erreur lors du virement: {str(ex)}", "red")

    

    def handle_transfer(self, e):

        """Méthode legacy - redirige vers la vérification"""

        self.verify_recipient(e)

    

    def show_history(self):

        transactions = self.db.execute_query(

            """SELECT t.* FROM transactions t

               JOIN accounts a ON t.account_id = a.id

               WHERE a.user_id = %s

               ORDER BY t.created_at DESC""",

            (self.current_user['id'],),

            fetch=True

        )

        

        table = ft.DataTable(

            columns=[

                ft.DataColumn(ft.Text("Date")),

                ft.DataColumn(ft.Text("Type")),

                ft.DataColumn(ft.Text("Description")),

                ft.DataColumn(ft.Text("Montant")),

                ft.DataColumn(ft.Text("Solde après")),

            ],

            rows=[]

        )

        

        if transactions:

            for t in transactions:

                color = "green" if t['transaction_type'] in ['depot', 'virement'] else "red"

                sign = "+" if t['transaction_type'] in ['depot', 'virement'] else "-"

                

                table.rows.append(

                    ft.DataRow(cells=[

                        ft.DataCell(ft.Text(str(t['created_at']))),

                        ft.DataCell(ft.Text(t['transaction_type'].capitalize())),

                        ft.DataCell(ft.Text(t['description'] or "-")),

                        ft.DataCell(ft.Text(f"{sign}{self.currency_symbol}{float(t['amount']):,.2f}", color=color)),

                        ft.DataCell(ft.Text(f"{self.currency_symbol}{float(t['balance_after']):,.2f}")),

                    ])

                )

        

        self.content_area.content = ft.Column([

            ft.Text("Historique des transactions", size=28, weight=ft.FontWeight.BOLD),

            ft.Divider(),

            ft.Container(content=table, expand=True)

        ], scroll=ft.ScrollMode.AUTO)

        

        if self.content_area.page:

            self.content_area.update()

    

    def show_accounts(self):

        accounts = self.db.execute_query(

            "SELECT * FROM accounts WHERE user_id = %s",

            (self.current_user['id'],),

            fetch=True

        )

        

        cards = []

        if accounts:

            for acc in accounts:

                acc_num = acc.get('account_number', 'N/A')

                status_color = "#4caf50" if acc['status'] == 'actif' else "#f44336"

                cards.append(

                    ft.Card(

                        content=ft.Container(

                            content=ft.Column([

                                ft.Row([

                                    ft.Text(acc['account_type'].capitalize(), size=20, weight=ft.FontWeight.BOLD),

                                    ft.Container(

                                        content=ft.Text(acc['status'].upper(), color="white", size=12),

                                        bgcolor=status_color,

                                        padding=ft.padding.symmetric(horizontal=10, vertical=5),

                                        border_radius=20

                                    )

                                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

                                ft.Divider(),

                                ft.Container(

                                    bgcolor="#1a237e",

                                    border_radius=8,

                                    padding=12,

                                    content=ft.Column([

                                        ft.Text("NUMÉRO DE COMPTE", size=11, color="white"),

                                        ft.Row([

                                            ft.Text(acc_num, size=16, color="white", weight=ft.FontWeight.BOLD),

                                            ft.IconButton(

                                                icon=ft.Icons.COPY,

                                                icon_color="white",

                                                tooltip="Copier",

                                                on_click=lambda e, num=acc_num: self.copy_to_clipboard(num, "Numéro de compte")

                                            )

                                        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

                                    ])

                                ),

                                ft.Divider(),

                                ft.Text(f"{self.currency_symbol}{float(acc['balance']):,.2f}",

                                       size=28, weight=ft.FontWeight.BOLD, color="#1a237e")

                            ]),

                            padding=25,

                            width=350

                        )

                    )

                )

        else:

            cards.append(ft.Text("Aucun compte trouvé", color="red"))

        

        self.content_area.content = ft.Column([

            ft.Text("Mes comptes", size=28, weight=ft.FontWeight.BOLD),

            ft.Divider(),

            ft.Row(cards, wrap=True, spacing=20),

            ft.Divider(height=30),

            ft.ElevatedButton(

                "Ouvrir un nouveau compte",

                on_click=lambda _: self.show_new_account_dialog()

            )

        ], scroll=ft.ScrollMode.AUTO)

        

        if self.content_area.page:

            self.content_area.update()

    

    def show_beneficiaries(self):

        beneficiaries = self.db.execute_query(

            "SELECT * FROM beneficiaries WHERE user_id = %s",

            (self.current_user['id'],),

            fetch=True

        )

        

        list_view = ft.ListView(spacing=10, expand=True)

        if beneficiaries:

            for b in beneficiaries:

                b_num = b.get('account_number', 'N/A')

                list_view.controls.append(

                    ft.Card(

                        content=ft.Container(

                            content=ft.Column([

                                ft.ListTile(

                                    title=ft.Text(b['name'], weight=ft.FontWeight.BOLD, size=18),

                                    subtitle=ft.Text(b['bank_name'] or 'Notre banque'),

                                    trailing=ft.IconButton(

                                        icon=ft.Icons.DELETE,

                                        icon_color="red",

                                        tooltip="Supprimer",

                                        on_click=lambda e, id=b['id']: self.delete_beneficiary(id)

                                    )

                                ),

                                ft.Divider(),

                                ft.Container(

                                    bgcolor="#e8eaf6",

                                    border_radius=8,

                                    padding=12,

                                    content=ft.Row([

                                        ft.Column([

                                            ft.Text("NUMÉRO DE COMPTE", size=11, color="#666"),

                                            ft.Text(b_num, size=16, weight=ft.FontWeight.BOLD, color="#1a237e")

                                        ]),

                                        ft.IconButton(

                                            icon=ft.Icons.COPY,

                                            icon_color="#1a237e",

                                            tooltip="Copier le numéro",

                                            on_click=lambda e, num=b_num: self.copy_to_clipboard(num, "Numéro de compte")

                                        )

                                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

                                )

                            ]),

                            padding=10

                        )

                    )

                )

        else:

            list_view.controls.append(

                ft.Container(

                    content=ft.Text("Aucun bénéficiaire enregistré", color="#999"),

                    expand=True

                )

            )

        

        self.content_area.content = ft.Column([

            ft.Row([

                ft.Text("Bénéficiaires", size=28, weight=ft.FontWeight.BOLD),

                ft.ElevatedButton("➕ Ajouter un bénéficiaire", on_click=lambda _: self.show_add_beneficiary_dialog())

            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

            ft.Divider(),

            list_view

        ], scroll=ft.ScrollMode.AUTO)

        

        if self.content_area.page:

            self.content_area.update()

    

    def show_deposit_dialog(self):

        amount_field = ft.TextField(label=f"Montant à déposer ({self.currency_code})", prefix=ft.Text(f"{self.currency_symbol} "))

        

        def confirm_deposit(e):

            try:

                amount = Decimal(amount_field.value)

                if amount <= 0:

                    self.show_snackbar("Montant invalide", "red")

                    return

                

                account = self.db.execute_query(

                    "SELECT balance FROM accounts WHERE id = %s",

                    (self.current_account['id'],),

                    fetch=True

                )[0]

                

                current_balance = Decimal(str(account['balance']))

                new_balance = current_balance + amount

                

                self.db.execute_query(

                    "UPDATE accounts SET balance = %s WHERE id = %s",

                    (new_balance, self.current_account['id'])

                )

                

                self.db.execute_query(

                    """INSERT INTO transactions (account_id, transaction_type, amount, description, balance_after)

                       VALUES (%s, 'depot', %s, 'Dépôt en agence', %s)""",

                    (self.current_account['id'], amount, new_balance)

                )

                

                self.close_dialog()

                self.show_snackbar(f"Dépôt de {self.currency_symbol}{float(amount):.2f} effectué", "green")

                self.show_overview()

                

            except ValueError:

                self.show_snackbar("Montant invalide", "red")

        

        self.dialog = ft.AlertDialog(

            title=ft.Text("Effectuer un dépôt"),

            content=amount_field,

            actions=[

                ft.TextButton("Annuler", on_click=lambda _: self.close_dialog()),

                ft.ElevatedButton("Confirmer", on_click=confirm_deposit)

            ]

        )

        self.page.overlay.append(self.dialog)

        self.dialog.open = True

        self.page.update()

    

    def show_withdraw_dialog(self):

        amount_field = ft.TextField(label=f"Montant à retirer ({self.currency_code})", prefix=ft.Text(f"{self.currency_symbol} "))

        

        def confirm_withdraw(e):

            try:

                amount = Decimal(amount_field.value)

                if amount <= 0:

                    self.show_snackbar("Montant invalide", "red")

                    return

                

                account = self.db.execute_query(

                    "SELECT balance FROM accounts WHERE id = %s",

                    (self.current_account['id'],),

                    fetch=True

                )[0]

                

                current_balance = Decimal(str(account['balance']))

                

                if current_balance < amount:

                    self.show_snackbar("Solde insuffisant", "red")

                    return

                

                new_balance = current_balance - amount

                

                self.db.execute_query(

                    "UPDATE accounts SET balance = %s WHERE id = %s",

                    (new_balance, self.current_account['id'])

                )

                

                self.db.execute_query(

                    """INSERT INTO transactions (account_id, transaction_type, amount, description, balance_after)

                       VALUES (%s, 'retrait', %s, 'Retrait en agence', %s)""",

                    (self.current_account['id'], amount, new_balance)

                )

                

                self.close_dialog()

                self.show_snackbar(f"Retrait de {self.currency_symbol}{float(amount):.2f} effectué", "green")

                self.show_overview()

                

            except ValueError:

                self.show_snackbar("Montant invalide", "red")

        

        self.dialog = ft.AlertDialog(

            title=ft.Text("Effectuer un retrait"),

            content=amount_field,

            actions=[

                ft.TextButton("Annuler", on_click=lambda _: self.close_dialog()),

                ft.ElevatedButton("Confirmer", on_click=confirm_withdraw)

            ]

        )

        self.page.overlay.append(self.dialog)

        self.dialog.open = True

        self.page.update()

    

    def show_transfer_dialog(self):

        self.show_transfers()

        self.nav_rail.selected_index = 1

        if self.nav_rail.page:

            self.nav_rail.update()

    

    def show_new_account_dialog(self):

        type_dropdown = ft.Dropdown(

            label="Type de compte",

            options=[

                ft.dropdown.Option("courant", "Compte courant"),

                ft.dropdown.Option("epargne", "Compte épargne"),

                ft.dropdown.Option("entreprise", "Compte entreprise")

            ]

        )

        

        def create_account(e):

            if not type_dropdown.value:

                self.show_snackbar("Veuillez sélectionner un type de compte", "red")

                return

            

            account_num = self.generate_account_number()

            self.db.execute_query(

                "INSERT INTO accounts (user_id, account_number, account_type, currency) VALUES (%s, %s, %s, 'USD')",

                (self.current_user['id'], account_num, type_dropdown.value)

            )

            

            self.close_dialog()

            self.show_snackbar(f"Nouveau compte créé: {account_num}", "green")

            self.show_accounts()

        

        self.dialog = ft.AlertDialog(

            title=ft.Text("Ouvrir un nouveau compte"),

            content=type_dropdown,

            actions=[

                ft.TextButton("Annuler", on_click=lambda _: self.close_dialog()),

                ft.ElevatedButton("Créer", on_click=create_account)

            ]

        )

        self.page.overlay.append(self.dialog)

        self.dialog.open = True

        self.page.update()

    

    def show_add_beneficiary_dialog(self):

        name_field = ft.TextField(label="Nom du bénéficiaire *")

        account_field = ft.TextField(

            label="Numéro de compte *",

            hint_text="Ex: US1234ABCD26"

        )

        bank_field = ft.TextField(label="Banque (optionnel)")

        

        def add_beneficiary(e):

            if not name_field.value or not account_field.value:

                self.show_snackbar("Veuillez remplir tous les champs obligatoires", "red")

                return

            

            self.db.execute_query(

                "INSERT INTO beneficiaries (user_id, name, account_number, bank_name) VALUES (%s, %s, %s, %s)",

                (self.current_user['id'], name_field.value, account_field.value, bank_field.value)

            )

            

            self.close_dialog()

            self.show_snackbar("Bénéficiaire ajouté", "green")

            self.show_beneficiaries()

        

        self.dialog = ft.AlertDialog(

            title=ft.Text("Ajouter un bénéficiaire"),

            content=ft.Column([name_field, account_field, bank_field], spacing=10, tight=True),

            actions=[

                ft.TextButton("Annuler", on_click=lambda _: self.close_dialog()),

                ft.ElevatedButton("Ajouter", on_click=add_beneficiary)

            ]

        )

        self.page.overlay.append(self.dialog)

        self.dialog.open = True

        self.page.update()

    

    def close_dialog(self):

        if self.dialog and self.dialog in self.page.overlay:

            self.dialog.open = False

            self.page.update()

            

            dialog_to_remove = self.dialog

            def cleanup(e):

                if dialog_to_remove in self.page.overlay:

                    self.page.overlay.remove(dialog_to_remove)

            

            dialog_to_remove.on_dismiss = cleanup

            self.dialog = None

    

    def delete_beneficiary(self, beneficiary_id):

        self.db.execute_query("DELETE FROM beneficiaries WHERE id = %s", (beneficiary_id,))

        self.show_snackbar("Bénéficiaire supprimé", "green")

        self.show_beneficiaries()

    

    def show_profile(self, e):

        self.content_area.content = ft.Column([

            ft.Text("Mon profil", size=28, weight=ft.FontWeight.BOLD),

            ft.Divider(),

            ft.Card(

                content=ft.Container(

                    content=ft.Column([

                        ft.ListTile(

                            title=ft.Text(self.current_user['full_name'], size=20, weight=ft.FontWeight.BOLD),

                            subtitle=ft.Text(f"@{self.current_user['username']}")

                        ),

                        ft.Divider(),

                        ft.ListTile(title=ft.Text("Email"), subtitle=ft.Text(self.current_user['email'])),

                        ft.ListTile(title=ft.Text("Téléphone"), subtitle=ft.Text(self.current_user['phone'] or "Non renseigné")),

                        ft.ListTile(title=ft.Text("Adresse"), subtitle=ft.Text(self.current_user['address'] or "Non renseignée")),

                        ft.ListTile(title=ft.Text("Membre depuis"), subtitle=ft.Text(str(self.current_user['created_at']))),

                    ]),

                    padding=20

                )

            )

        ], scroll=ft.ScrollMode.AUTO)

        

        if self.content_area.page:

            self.content_area.update()

    

    def show_admin_dashboard(self):

        print("AFFICHAGE ADMIN DASHBOARD...")

        self.page.controls.clear()

        self.page.appbar = ft.AppBar(

            title=ft.Text("Administration - BankSystem Pro", color="white"),

            bgcolor="#1a237e",

            actions=[ft.TextButton("Déconnexion", on_click=self.logout, style=ft.ButtonStyle(color="white"))]

        )

        

        stats = self.db.execute_query("""

            SELECT 

                (SELECT COUNT(*) FROM users WHERE is_admin = FALSE) as total_users,

                (SELECT COUNT(*) FROM accounts) as total_accounts,

                (SELECT SUM(balance) FROM accounts) as total_balance,

                (SELECT COUNT(*) FROM transactions) as total_transactions

        """, fetch=True)[0]

        

        stats_row = ft.Row([

            self._build_stat_card("Utilisateurs", stats['total_users'], "#2196f3"),

            self._build_stat_card("Comptes", stats['total_accounts'], "#4caf50"),

            self._build_stat_card("Solde total", f"{self.currency_symbol}{float(stats['total_balance']):,.2f}", "#ff9800"),

            self._build_stat_card("Transactions", stats['total_transactions'], "#9c27b0"),

        ], spacing=20)

        

        users = self.db.execute_query(

            "SELECT id, username, full_name, email, created_at, is_active FROM users WHERE is_admin = FALSE",

            fetch=True

        )

        

        users_table = ft.DataTable(

            columns=[

                ft.DataColumn(ft.Text("ID")),

                ft.DataColumn(ft.Text("Utilisateur")),

                ft.DataColumn(ft.Text("Nom")),

                ft.DataColumn(ft.Text("Email")),

                ft.DataColumn(ft.Text("Date d'inscription")),

                ft.DataColumn(ft.Text("Statut")),

                ft.DataColumn(ft.Text("Actions")),

            ],

            rows=[]

        )

        

        if users:

            for u in users:

                users_table.rows.append(

                    ft.DataRow(cells=[

                        ft.DataCell(ft.Text(str(u['id']))),

                        ft.DataCell(ft.Text(u['username'])),

                        ft.DataCell(ft.Text(u['full_name'])),

                        ft.DataCell(ft.Text(u['email'])),

                        ft.DataCell(ft.Text(str(u['created_at']))),

                        ft.DataCell(

                            ft.Container(

                                content=ft.Text("ACTIF" if u['is_active'] else "BLOQUÉ", color="white", size=12),

                                bgcolor="#4caf50" if u['is_active'] else "#f44336",

                                padding=ft.padding.symmetric(horizontal=10, vertical=5),

                                border_radius=20

                            )

                        ),

                        ft.DataCell(

                            ft.Row([

                                ft.TextButton("Modifier"),

                                ft.TextButton("Supprimer", style=ft.ButtonStyle(color="red"))

                            ])

                        )

                    ])

                )

        

        self.page.add(

            ft.Container(

                content=ft.Column([

                    ft.Text("Tableau de bord administrateur", size=28, weight=ft.FontWeight.BOLD),

                    ft.Divider(),

                    stats_row,

                    ft.Divider(height=30),

                    ft.Text("Gestion des utilisateurs", size=20, weight=ft.FontWeight.BOLD),

                    ft.Container(content=users_table, expand=True)

                ], scroll=ft.ScrollMode.AUTO),

                padding=30,

                expand=True

            )

        )

        self.page.update()

        print("ADMIN DASHBOARD AFFICHÉ")

    

    def _build_stat_card(self, title, value, color):

        display_value = value

        if isinstance(value, Decimal):

            display_value = f"{float(value):,.2f}"

        return ft.Card(

            content=ft.Container(

                content=ft.Column([

                    ft.Text(str(display_value), size=28, weight=ft.FontWeight.BOLD, color=color),

                    ft.Text(title, color="#666")

                ]),

                padding=20,

                width=250

            ),

            bgcolor="#fff"

        )

    

    def logout(self, e=None):

        print("DÉCONNEXION...")

        self.show_snackbar("Déconnexion réussie", "green")

        self.current_user = None

        self.current_account = None

        self.page.appbar = None

        self.show_login()



def main(page: ft.Page):

    print("DÉMARRAGE MAIN...")

    app = BankApp()

    app.main(page)

    print("MAIN TERMINÉ")



print("FICHIER CHARGÉ")

ft.app(target=main)