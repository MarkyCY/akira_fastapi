from models.harem_report import HaremReport
from database.mongo import get_db

async def get_harem_report():
    db = await get_db()
    Stats = db.stats

    pipeline = [
        {"$match": {"_id": "harem_report"}},

        # 1) Crear lista de todos los user_id como strings
        {
            "$addFields": {
                "all_ids": {
                    "$concatArrays": [
                        {"$map": {
                            "input": {"$ifNull": ["$husbandos", []]},
                            "as": "h",
                            "in": {"$toString": "$$h.user_id"}
                        }},
                        {"$map": {
                            "input": {"$ifNull": ["$waifus", []]},
                            "as": "w",
                            "in": {"$toString": "$$w.user_id"}
                        }}
                    ]
                }
            }
        },

        # 2) Buscar avatares en la colección users
        {
            "$lookup": {
                "from": "users",
                "let": {"ids": "$all_ids"},
                "pipeline": [
                    {"$match": {
                        "$expr": {"$in": [{"$toString": "$user_id"}, "$$ids"]}
                    }},
                    {"$project": {"_id": 0, "user_id": 1, "avatar": 1}}
                ],
                "as": "user_docs"
            }
        },

        # 3) Agregar el campo avatar a cada entrada de husbandos y waifus
        {
            "$addFields": {
                "husbandos": {
                    "$map": {
                        "input": {"$ifNull": ["$husbandos", []]},
                        "as": "h",
                        "in": {
                            "$mergeObjects": [
                                "$$h",
                                {"avatar": {
                                    "$let": {
                                        "vars": {
                                            "f": {"$arrayElemAt": [
                                                {"$filter": {
                                                    "input": "$user_docs",
                                                    "as": "d",
                                                    "cond": {"$eq": [
                                                        {"$toString": "$$d.user_id"},
                                                        {"$toString": "$$h.user_id"}
                                                    ]}
                                                }},
                                                0
                                            ]}
                                        },
                                        "in": {
                                            "$cond": [
                                                {"$or": [
                                                    {"$eq": ["$$f", None]},
                                                    {"$eq": ["$$f.avatar", ""]}
                                                ]},
                                                None,
                                                "$$f.avatar"
                                            ]
                                        }
                                    }
                                }}
                            ]
                        }
                    }
                },
                "waifus": {
                    "$map": {
                        "input": {"$ifNull": ["$waifus", []]},
                        "as": "w",
                        "in": {
                            "$mergeObjects": [
                                "$$w",
                                {"avatar": {
                                    "$let": {
                                        "vars": {
                                            "f": {"$arrayElemAt": [
                                                {"$filter": {
                                                    "input": "$user_docs",
                                                    "as": "d",
                                                    "cond": {"$eq": [
                                                        {"$toString": "$$d.user_id"},
                                                        {"$toString": "$$w.user_id"}
                                                    ]}
                                                }},
                                                0
                                            ]}
                                        },
                                        "in": {
                                            "$cond": [
                                                {"$or": [
                                                    {"$eq": ["$$f", None]},
                                                    {"$eq": ["$$f.avatar", ""]}
                                                ]},
                                                None,
                                                "$$f.avatar"
                                            ]
                                        }
                                    }
                                }}
                            ]
                        }
                    }
                }
            }
        },

        # 4) Eliminar campos temporales
        {"$project": {"all_ids": 0, "user_docs": 0}}
    ]

    cursor = Stats.aggregate(pipeline)
    result = await cursor.to_list(length=1)

    if not result:
        return None

    return HaremReport(**result[0])