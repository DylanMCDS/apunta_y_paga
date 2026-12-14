from app.services.whatsapp.commands import Command, menu

COMMAND = Command(words=("ayuda", "hola", "menu", "menú"), priority=0, handler=menu)
