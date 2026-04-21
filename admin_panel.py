import flet as ft
from database_enhanced import DatabaseEnhanced

class AdminPanel:
    def __init__(self):
        self.db = DatabaseEnhanced()
    
    def main(self, page: ft.Page):
        page.title = "Panel Administrateur"
        page.theme_mode = ft.ThemeMode.LIGHT
        page.window_width = 1400
        page.window_height = 900
        
        # Interface admin pour gérer les demandes de prêt, utilisateurs, etc.
        # À implémenter selon vos besoins
        
        page.add(ft.Text("Panel Admin - En construction"))