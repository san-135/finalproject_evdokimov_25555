from valutatrade_hub.infra.database import DatabaseManager
DbManager = DatabaseManager()


def generate_user_id() -> int:
    users = DbManager.load('users.json')
    return (max(user['user_id'] for user in users) + 1) if users else 1
