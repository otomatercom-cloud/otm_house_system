{
    "name": "Otomater House Gallery",
    "summary": "Photo gallery with categories, synced from Google Drive / OneDrive folders",
    "version": "19.0.1.0.0",
    "category": "Customizations",
    "author": "Otomater",
    "website": "https://otomater.com",
    "license": "OPL-1",
    "depends": ["otm_house_system"],
    "data": [
        "security/ir.model.access.csv",
        "data/cron.xml",
        "views/gallery_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": False,
}
