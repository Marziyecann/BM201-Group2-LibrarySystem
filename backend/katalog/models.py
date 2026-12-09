from django.db import models
from django.utils import timezone


class Author(models.Model):
    name = models.CharField(max_length=200)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Publisher(models.Model):
    name = models.CharField(max_length=200, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Book(models.Model):
    # Seed edilen kitaplarda id = goodbooks-10k book_id; ML ciktilari bu id ile eslesir.
    title = models.CharField(max_length=300)
    turkish_title = models.CharField(max_length=300, blank=True)
    isbn = models.CharField(max_length=13, blank=True, db_index=True)
    year = models.IntegerField(null=True, blank=True)
    description = models.TextField(blank=True)
    publisher = models.ForeignKey(Publisher, null=True, blank=True, on_delete=models.PROTECT, related_name="books")
    authors = models.ManyToManyField(Author, related_name="books")  # BookAuthor ara tablosu
    categories = models.ManyToManyField(Category, blank=True, related_name="books")  # BookCategory
    cover_image = models.ImageField(upload_to="covers/", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    # auto_now_add degil: seed, kitaplari ilk oduncten once eklenmis gostermek icin tarihi kendisi verir.
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class Copy(models.Model):
    class Status(models.TextChoices):
        MUSAIT = "MUSAIT", "Müsait"
        ODUNCTE = "ODUNCTE", "Ödünçte"
        AYRILDI = "AYRILDI", "Ayrıldı"
        KAYIP = "KAYIP", "Kayıp"
        HASARLI = "HASARLI", "Hasarlı"
        HIZMET_DISI = "HIZMET_DISI", "Hizmet dışı"

    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="copies")
    barcode = models.CharField(max_length=32, unique=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.MUSAIT)
    acquired_date = models.DateField(default=timezone.localdate)

    class Meta:
        verbose_name_plural = "copies"

    def __str__(self):
        return self.barcode
