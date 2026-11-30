from pyspark.sql.types import (
    StringType,
    StructField,
    StructType,
)

TICKET_SCHEMA = StructType([
    StructField("ticket_id", StringType(), False),
    StructField("customer_id", StringType(), True),
    StructField("created_at", StringType(), True),
    StructField("message", StringType(), True),
    StructField("channel", StringType(), True),
    StructField("language", StringType(), True),
    StructField("product", StringType(), True),
    StructField("status", StringType(), True),
])