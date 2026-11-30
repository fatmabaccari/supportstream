from pyspark.sql import functions as F


def calculate_metrics(dataframe):

    events = dataframe.withWatermark(
        "created_at",
        "10 minutes",
    )

    return (
        events
        .groupBy(
            F.window(
                F.col("created_at"),
                "15 minutes",
                "1 minute",
            )
        )
        .agg(
            F.count("*").alias("ticket_count"),

            F.sum(
                F.when(
                    F.col("sentiment") == "negative",
                    1,
                ).otherwise(0)
            ).alias("negative_count"),

            F.sum(
                F.when(
                    F.col("priority") == "high",
                    1,
                ).otherwise(0)
            ).alias("urgent_count"),
        )
        .withColumn(
            "negative_percentage",
            F.when(
                F.col("ticket_count") > 0,
                F.col("negative_count") * 100
                / F.col("ticket_count"),
            ).otherwise(0),
        )
        .withColumn(
            "window_start",
            F.col("window.start"),
        )
        .withColumn(
            "window_end",
            F.col("window.end"),
        )
        .drop("window")
    )