from backend.config import database_path
from backend.database import initialize

if __name__ == '__main__':
    initialize(database_path())
    print('Database initialized.')

