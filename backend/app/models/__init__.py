"""模型集合，方便统一导入"""

from app.models.user import User
from app.models.item import Item
from app.models.film_photo import FilmPhoto

__all__ = ["User", "Item", "FilmPhoto"]
