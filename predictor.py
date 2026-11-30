import streamlit as st
import pandas as pd
from pathlib import Path
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.metrics import r2_score


@st.cache_resource(ttl=21600)
def train_model(updated):
    # Use real historical Chicago 311 records.
    path = Path(__file__).with_name("backup.csv")
    df = pd.read_csv(path)

    df["created_date"] = pd.to_datetime(
        df["created_date"], errors="coerce"
    )
    df["closed_date"] = pd.to_datetime(
        df["closed_date"], errors="coerce"
    )

    df["closure_days"] = (
        df["closed_date"] - df["created_date"]
    ).dt.total_seconds() / 86400

    df["community_area"] = pd.to_numeric(
        df["community_area"], errors="coerce"
    )

    # Remove records that cannot be used for training.
    df = df.dropna(subset=[
        "community_area", "closure_days",
        "created_date", "closed_date"
    ])

    df = df[
        (df["closure_days"] >= 0) &
        (df["community_area"].between(1, 77))
    ].copy()

    df = df.sort_values("created_date")
    df["month"] = df["created_date"].dt.month
    df["weekday"] = df["created_date"].dt.dayofweek

    if len(df) < 100:
        raise ValueError("Not enough historical data.")

    features = ["community_area", "month", "weekday"]

    # Test on newer reports, not records used for training.
    cutoff = df.iloc[int(len(df) * 0.8)]["created_date"]

    train = df[
        (df["created_date"] < cutoff) &
        (df["closed_date"] < cutoff)
    ]
    test = df[df["created_date"] >= cutoff]

    if train.empty or len(test) < 2:
        raise ValueError("Not enough training or testing data.")

    X_train = train[features]
    y_train = train["closure_days"]
    X_test = test[features]
    y_test = test["closure_days"]

    model = RandomForestRegressor(
        n_estimators=60,
        max_depth=12,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=2
    )

    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    mae = mean_absolute_error(y_test, predictions)
    r2 = r2_score(y_test, predictions)

    baseline = (y_test - y_train.median()).abs().mean()

    return model, mae, r2, baseline, len(train), len(test)


def show_predictor():
    st.header("Pothole Closure Time Predictor")

    st.write(
        "Estimate how long a pothole service request "
        "might take to close using machine learning "
        "and historical Chicago 311 data."
    )

    try:
        path = Path(__file__).with_name("backup.csv")
        model, mae, r2, baseline, train_n, test_n = (
            train_model(path.stat().st_mtime)
        )
    except Exception as exc:
        st.error(f"Predictor unavailable: {exc}")
        return

    area = st.selectbox(
        "Select Chicago community area",
        list(range(1, 78))
    )

    date = st.date_input("Expected reporting date")

    if st.button("Predict closure time"):
        inputs = pd.DataFrame([{
            "community_area": area,
            "month": date.month,
            "weekday": date.weekday()
        }])

        prediction = model.predict(inputs)[0]

        st.metric(
            "Estimated request closure time",
            f"{prediction:.1f} days"
        )

        st.info(
            "This is a statistical estimate, "
            "not an official city repair schedule."
        )

    st.subheader("Model Performance")

    a, b, c = st.columns(3)

    a.metric("Average error", f"{mae:.1f} days")
    b.metric("R-squared", f"{r2:.3f}")
    c.metric("Baseline error", f"{baseline:.1f} days")

    st.write(f"Training records: {train_n:,}")
    st.write(f"Held-out testing records: {test_n:,}")

    st.write(
        "The model uses community area, reporting month "
        "and day of the week to estimate closure time."
    )

    st.caption(
        "Lower average error is better. "
        "The baseline uses the median training closure time."
    )

    st.warning(
        "Limitations: The model learns from closed requests. "
        "Unresolved requests are excluded, which may bias "
        "estimates. Request closure does not necessarily "
        "mean a pothole was repaired."
    )

    st.caption(
        "Source: City of Chicago 311 Service Requests. "
        "Model: Random Forest Regression."
    )
