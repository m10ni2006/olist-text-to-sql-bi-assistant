from typing import Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def build_auto_chart(df: pd.DataFrame, question: str = "") -> Optional[go.Figure]:
    """
    Create an appropriate Plotly chart from a query result DataFrame,
    or return None if the data is too small/tabular for a chart.
    """
    if df is None or df.empty or len(df) < 2 or len(df.columns) < 2:
        return None

    # Identify datetime/date columns, numeric columns, and categorical/text columns
    datetime_cols = [
        col for col in df.columns if pd.api.types.is_datetime64_any_dtype(df[col])
    ]
    numeric_cols = [
        col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])
    ]
    category_cols = [
        col
        for col in df.columns
        if col not in datetime_cols and col not in numeric_cols
    ]

    if not numeric_cols:
        return None

    y_col = numeric_cols[0]

    # Case 1: Time series (datetime column + numeric column)
    if datetime_cols:
        x_col = datetime_cols[0]
        df_sorted = df.sort_values(by=x_col)
        fig = px.line(
            df_sorted,
            x=x_col,
            y=y_col,
            title=question or f"{y_col} over {x_col}",
            markers=True,
        )
        fig.update_layout(margin=dict(l=20, r=20, t=45, b=20))
        return fig

    # Case 2: Category + numeric metric (limit to top 15 rows for readability)
    if category_cols:
        x_col = category_cols[0]
        plot_df = df.head(15)
        fig = px.bar(
            plot_df,
            x=x_col,
            y=y_col,
            title=question or f"{y_col} by {x_col}",
        )
        fig.update_layout(margin=dict(l=20, r=20, t=45, b=20), xaxis_tickangle=-25)
        return fig

    # Case 3: Two numeric columns
    if len(numeric_cols) >= 2:
        fig = px.scatter(
            df.head(50),
            x=numeric_cols[0],
            y=numeric_cols[1],
            title=question or f"{numeric_cols[1]} vs {numeric_cols[0]}",
        )
        fig.update_layout(margin=dict(l=20, r=20, t=45, b=20))
        return fig

    return None


if __name__ == "__main__":
    sample_df = pd.DataFrame(
        {
            "category": ["beleza_saude", "relogios_presentes", "cama_mesa_banho"],
            "total_sales": [1441248.07, 1297664.90, 1241681.72],
        }
    )
    chart = build_auto_chart(sample_df, "Top Categories by Sales")
    print("Chart created successfully:", chart is not None)