"""Build the IEEE-format paper draft (Word) from the analysis outputs.

Numbers in the abstract, Results, Discussion and Conclusion are read from outputs/tables
(see results_text.py), so every reported value traces to the pipeline. Until the HCES files
have been processed, result slots appear as highlighted ⟦pending⟧ placeholders and no finding
is stated.

Usage:  python build_paper.py            (tables and figures from ../outputs)
        python build_paper.py <outputs>  (another outputs folder with tables/ and figures/)
"""
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import results_text as rt  # noqa: E402
from ieee_docx import Paper  # noqa: E402
from references import REFS  # noqa: E402

PHASE2 = HERE.parent
OUTPUTS = Path(sys.argv[1]) if len(sys.argv) > 1 else PHASE2 / "outputs"
TABLES = OUTPUTS / "tables"
FIGS = OUTPUTS / "figures"
OUT_READY = HERE / "Digital Device Expenditure in India - IEEE Paper Draft.docx"
OUT_PENDING = HERE / "Digital Device Expenditure in India - IEEE Paper Draft (results pending).docx"


def have(name):
    return (TABLES / name).exists()


def tab(name):
    return pd.read_csv(TABLES / name)


RESULTS_READY = all(have(n) for n in (
    "T01_sample_flow.csv", "T02_validation_national.csv", "T02b_validation_states.csv", "T03_groups.csv",
    "T03b_gaps.csv", "T04_categories.csv", "T05_states.csv", "T06_market_size.csv", "T07_logit.csv",
    "T07b_joint_tests.csv", "T08_gamma.csv", "T09_two_part_effects.csv", "T09b_category_models.csv",
    "T10_diagnostics.csv", "T10b_calibration.csv", "T11_sensitivity.csv", "T12_segments.csv",
    "T13_concentration.csv", "T14_possession.csv"))


def P(text):
    """Placeholder used before results exist."""
    return f"⟦{text}⟧"


def build():
    R = rt.load(TABLES) if RESULTS_READY else None
    pp = Paper(REFS)
    pp.title("Geographic and Socioeconomic Patterns in Digital Device Expenditure in India",
             "Evidence from HCES 2022–23 Using Survey-Weighted Two-Part Models")
    pp.authors([
        ("Rajath V Shanbhogue", "Dept. of Computer Science and Engineering (Data Science)",
         "RV College of Engineering, Bengaluru, India", "USN 1RV24CD039 · ⟦email⟧"),
        ("Siddhanth K Jain", "Dept. of Computer Science and Engineering (Data Science)",
         "RV College of Engineering, Bengaluru, India", "USN 1RV24CD051 · ⟦email⟧"),
        ("Nandini B", "Dept. of Industrial Engineering and Management",
         "RV College of Engineering, Bengaluru, India", "Faculty guide · ⟦email⟧"),
    ])

    pending_abstract = (
        "Digital devices are the entry point to India's digital economy, yet household spending on them "
        "is rarely measured directly. Using unit-level data from the Household Consumption Expenditure "
        "Survey (HCES) 2022–23, we profile annual household expenditure on mobile handsets, computers and "
        "tablets, and audio devices. We separate three quantities that averages conflate: whether a "
        "household buys in a year, how much buying households spend, and how spending divides between "
        "new purchases, second-hand purchases and repairs. Survey-weighted estimates with design-based "
        "confidence intervals are combined with a two-part model (a logit for purchase participation and a "
        "Gamma generalized linear model for positive spending) to estimate how expected device spending "
        "responds to household consumption, by sector and device category. "
        + P("Key results to be inserted from the analysis: participation rates, spending among buyers, "
            "the MPCE elasticity and its decomposition, and the state typology.")
        + " The data pipeline reproduces the official MPCE estimates before any analysis is reported. "
        "We discuss what the patterns imply for device makers, retailers, resale and repair businesses.")
    pp.abstract(
        rt.abstract(R) if RESULTS_READY else pending_abstract,
        "consumer durables, digital divide, household consumption expenditure survey, India, market "
        "segmentation, survey-weighted estimation, two-part model")

    # ------------------------------------------------------------------ I. Introduction
    pp.h1("Introduction")
    pp.para(
        "Smartphones, computers and audio accessories are the physical gateway to India's digital "
        "economy: they carry digital payments, online learning, work and access to public services. "
        "For households they are durable goods. Purchases are infrequent and lumpy, a device can be "
        "bought new or second-hand, and owning one leads to later spending on repairs. For firms, the "
        "same household decisions determine the size, geography and composition of the consumer-"
        "electronics market.")
    pp.para(
        "Most evidence on India's digital divide measures access rather than expenditure. In 2017–18, "
        "for example, 4.4% of rural and 23.4% of urban households had a computer [@pib2019; @kumar2024]. "
        "Other studies relate digital access to wealth, education and infrastructure [@guha2021; "
        "@chandra2024; @laskar2023] and to the use of digital financial services [@nandru2024]. Access and "
        "spending are different quantities, however. A household that already owns a phone may not buy one "
        "in a given year, and a low average expenditure can reflect either few buyers or small purchases. "
        "Combining repairs with purchases further blurs what is being measured.")
    pp.para(
        "HCES 2022–23, conducted by the National Statistical Office (NSO) from August 2022 to July 2023, "
        "records for every sampled household the value of first-hand purchases, second-hand purchases and "
        "repair and maintenance of mobile handsets, computers and audio devices over the previous 365 days "
        "[@nso2024]. These records make it possible to measure both margins of device demand, and the "
        "composition of spending, for a nationally representative sample of 261,746 households.")
    pp.para(
        "This paper asks: *how do digital-device purchase participation, expenditure and spending "
        "composition differ across geography and household economic circumstances, and what business "
        "decisions could these patterns inform?* The objectives are to (i) quantify participation and "
        "spending, (ii) measure rural–urban, State/UT and consumption-group disparities, (iii) separate "
        "first-hand, second-hand and repair expenditure, and (iv) identify household and regional "
        "segments relevant to manufacturers, retailers, resale firms and repair providers.")
    pp.para("The contributions are as follows.", indent=True)
    pp.bullets([
        "A household-level dataset built from the unit-level HCES files, validated against the official "
        "MPCE estimates, that isolates expenditure on three device categories.",
        "Survey-weighted estimates of participation, spending among buyers and new/second-hand/repair "
        "composition, with design-based 95% confidence intervals, by sector, consumption quintile and "
        "State/UT.",
        "A two-part model that decomposes the consumption elasticity of expected device spending into a "
        "participation margin and an intensity margin, overall, by sector and by category.",
        "A State/UT market typology and segment-level implications, with a reproducible open pipeline "
        "suitable for later survey rounds.",
    ])
    pp.para("Section II reviews related work, Section III describes the data, Section IV the methods, "
            "Section V the results, Section VI discusses implications and limitations, and Section VII "
            "concludes.")

    # ------------------------------------------------------------------ II. Related work
    pp.h1("Related Work")
    pp.h2("Digital access and inequality in India")
    pp.para(
        "Household computer availability in India rose slowly and remains unequal across States and "
        "between rural and urban areas [@kumar2024]. Using a demand–supply framework, Guha and Mukerji "
        "relate the digital divide to income, education and infrastructure [@guha2021]. Chandra *et al.* "
        "document wealth-related inequality in women's internet use in the fifth National Family Health "
        "Survey [@chandra2024], and Laskar describes how rural and urban digital inequalities in Assam "
        "reflect socioeconomic capabilities [@laskar2023]. Nandru *et al.* link education, income and "
        "residence to the ownership of digital financial services [@nandru2024]. These studies establish "
        "who has access, but not what households spend on devices.")
    pp.h2("Household consumption and durable goods")
    pp.para(
        "Using HCES 2022–23, Swaroop *et al.* find that internet-connected households record higher total "
        "and durable-goods expenditure [@swaroop2026]. Sinha's extended linear expenditure system for "
        "households in Bihar shows that durables respond strongly to total expenditure [@sinha2022], "
        "consistent with Engel-curve reasoning in consumer theory [@deaton1980]. Neither isolates digital "
        "devices or separates the purchase decision from the amount spent.")
    pp.h2("Second-hand, refurbished and repair markets")
    pp.para(
        "Research on circular electronics focuses on intentions and perceptions. Wallner *et al.* map "
        "factors behind intentions to buy refurbished speakers and earbuds in a mainly UK sample "
        "[@wallner2024]; Agostini *et al.* show that seller reputation and distribution shape perceived "
        "risk and intention to buy refurbished smartphones [@agostini2021]; and Barkhi *et al.* identify "
        "reputation, price, brand, warranty and quality as priorities in social-media discussions "
        "[@barkhi2024]. Observed household spending on used devices and repairs in India is not studied.")
    pp.h2("Modelling expenditure with many zeros")
    pp.para(
        "When many households report zero spending in the reference period, two-part models separate the "
        "probability of a positive outcome from its conditional level [@duan1983]. Recent applications "
        "use a logit for participation with a conditional quantity model for food purchases [@melo2024], "
        "a logit with log-linear spending for immunization expenditure in India [@srivastava2021], and a "
        "survey-weighted logit with a Gamma log-link model for health expenditure [@zavras2023]. Gamma "
        "models avoid the retransformation problem of logged outcomes [@manning2001; @duan1983smear]. "
        "Design-based variance estimation for such models follows Binder [@binder1983] and Lumley "
        "[@lumley2004].")
    lit = [
        ["Swaroop 2026 [@swaroop2026]", "HCES 2022–23; IV, matching", "Connected households spend more, incl. durables", "No device-level split"],
        ["Kumar 2024 [@kumar2024]", "NSS 71/75, UDISE; descriptive", "Computer availability: 4.4% rural, 23.4% urban (2017–18)", "Availability, not spending"],
        ["Guha 2021 [@guha2021]", "State data; demand–supply models", "Income, education, infrastructure drive access", "Aggregate access only"],
        ["Chandra 2024 [@chandra2024]", "NFHS-5; concentration index", "Internet use favours wealthier women", "Use, not expenditure"],
        ["Laskar 2023 [@laskar2023]", "Assam; qualitative", "Local divides reflect capabilities", "Not quantified nationally"],
        ["Sinha 2022 [@sinha2022]", "267 Bihar households; ELES", "Durables highly responsive to budget", "Local, broad categories"],
        ["Nandru 2024 [@nandru2024]", "Findex 2021; logit", "Socioeconomic gaps in digital finance", "Services, not devices"],
        ["Wallner 2024 [@wallner2024]", "1,801 respondents; network analysis", "Risk and value shape refurbished intentions", "Intentions, mainly UK"],
        ["Agostini 2021 [@agostini2021]", "Survey; SEM", "Reputation and distribution affect intentions", "No transaction data"],
        ["Barkhi 2024 [@barkhi2024]", "60,000+ posts, experts", "Price, brand, warranty priorities", "Not representative spending"],
    ]
    pp.table(["Study", "Data and method", "Main finding", "Gap addressed here"], lit,
             "Related studies and the gap addressed", widths_mm=[19, 22, 26, 21], size=6.5)
    pp.h2("Research gap")
    pp.para(
        "No study we reviewed measures, for a nationally representative Indian sample, both margins of "
        "digital-device demand together with the split between new purchases, second-hand purchases and "
        "repairs, while accounting for the survey design. This paper fills that gap with HCES 2022–23 and "
        "relates the patterns to consumption levels, geography and household characteristics.")

    # ------------------------------------------------------------------ III. Data
    pp.h1("Data and Variables")
    pp.h2("Survey and sample")
    pp.para(
        "HCES 2022–23 covered 261,746 households (155,014 rural and 106,732 urban) in 8,723 villages and "
        "6,115 urban blocks [@nso2024]. First-stage units (villages, urban blocks or sub-units) were "
        "selected by simple random sampling without replacement within strata formed by State/UT and "
        "sector, and 18 households were selected from each in three second-stage strata. Each household "
        "was visited three times, in random order, for the food (FDQ), consumables and services (CSQ) and "
        "durable goods (DGQ) questionnaires. We use the anonymized unit-level files and official "
        "multipliers released by the Ministry of Statistics and Programme Implementation [@microdata].")
    pp.h2("Device basket and outcomes")
    pp.para(
        "The basket contains three DGQ Section 14.1 item codes: mobile handsets (623); PCs, laptops, "
        "tablets and other peripherals including software (622); and headphones, earphones, Bluetooth "
        "devices and speakers (035) [@nso2024, p. D47]. Each is a combined category with no brand or model "
        "field. For each household *h* the survey records, over 365 days, first-hand purchase value "
        "*F*, second-hand purchase value *S* and repair and maintenance cost *R*. We define acquisition "
        "spending *A = F + S*, total device spending *D = A + R*, and purchase participation *Y* = 1 if "
        "*A* > 0. The composition of spending is measured by the shares *F/D*, *S/D* and *R/D*.")
    pp.h2("Consumption level and covariates")
    pp.para(
        "Monthly per capita consumption expenditure (MPCE) follows the official estimator [@nso2024, "
        "App. B]. With *E1*, *E2* and *E3* the 30-day food, consumables-and-services and durables "
        "expenditure, and *P1*, *P2* and *P3* the household sizes recorded at the corresponding visits,")
    pp.equation("MPCEₕ = E1ₕ/P1ₕ + E2ₕ/P2ₕ + E3ₕ/P3ₕ")
    pp.para(
        "Values recorded for 7-day and 365-day reference periods are converted to 30 days. Like the official "
        "estimates, *E2* excludes the imputed rent of owner-occupied dwellings (item 539), which the CSQ summary "
        "records but MPCE omits.", indent=False)
    pp.para(
        "Because device spending is itself part of MPCE, the explanatory consumption measure removes the "
        "basket's own contribution,")
    pp.equation("M*ₕ = MPCEₕ − (30/365)·Dₕ / P3ₕ")
    pp.para(
        "MPCE measures consumption, not income. Households are grouped into national household-weighted "
        "quintiles of *M*\u2217. Covariates are sector, State/UT, household size, the head's age group, sex and "
        "education, household type (self-employed, regular wage/salary, casual labour, others) and social "
        "group. An extended specification adds the share of members aged five or above who used the "
        "internet in the last 30 days and the number of members aged 15–29.", indent=False)
    pp.h2("Data preparation and validation")
    pp.para(
        "A Python pipeline reads the seven survey files used here directly from the official SPSS "
        "format, records their checksums and record counts, joins them on the NSS household key, and "
        "logs every exclusion. It checks that each item's recorded total equals the sum of its components "
        "and that the personal-goods sub-total agrees across files. Before any analysis, the pipeline "
        "must reproduce the published all-India average MPCE (Rs 3,773.05 rural, Rs 6,458.69 urban), "
        "durable-goods spending per person (Rs 260.10 and Rs 462.96) and State/UT MPCE [@nso2024]. "
        + ("Section V-A reports the comparison." if RESULTS_READY
           else P("Validation table (Table II) and sample flow to be inserted after the run.")))

    # ------------------------------------------------------------------ IV. Methods
    pp.h1("Methodology")
    pp.h2("Design-based estimation")
    pp.para(
        "Population shares and means are ratio estimators with household multipliers *wₕ*. For an "
        "outcome *y* and domain *d*,")
    pp.equation("R̂(d) = Σₕ wₕ yₕ 1(h ∈ d) / Σₕ wₕ xₕ 1(h ∈ d)")
    pp.para(
        "where *x* = 1 for a mean or share and *x = Y* for spending among buyers. Standard errors use "
        "Taylor linearization with first-stage units as primary sampling units within strata "
        "[@binder1983; @lumley2004]:", indent=False)
    pp.equation("V̂(R̂) = Σₛ nₛ/(nₛ−1) Σᵢ (uₛᵢ − ūₛ)²")
    pp.para(
        "where uₛᵢ is the sum of wₕ(yₕ − R̂xₕ)·1(h ∈ d)/X̂ over the households of first-stage unit *i* in "
        "stratum *s*, nₛ is the number of first-stage units in the stratum and X̂ the estimated denominator. "
        "Out-of-domain households are kept in the variance computation, which is the correct treatment of "
        "domains. Differences between groups are tested with the same linearized contributions.", indent=False)
    pp.h2("Two-part model")
    pp.para("Participation is modelled by a survey-weighted logit and positive spending by a Gamma "
            "generalized linear model with a log link [@duan1983; @zavras2023]:")
    pp.equation("logit P(Aₕ > 0 | xₕ) = xₕ′β")
    pp.equation("ln E(Aₕ | Aₕ > 0, xₕ) = xₕ′α")
    pp.equation("E(Aₕ | xₕ) = P(Aₕ > 0 | xₕ) · E(Aₕ | Aₕ > 0, xₕ)")
    pp.para(
        "Both parts are fitted by weighted pseudo-maximum likelihood; their joint covariance is the "
        "design-based sandwich estimator, so that combined quantities carry correct standard errors. "
        "With ln *M*\u2217 among the regressors, with coefficients β₁ and α₁ in the two parts, the elasticity "
        "of expected spending with respect to consumption is", indent=False)
    pp.equation("ε = β₁ (1 − p(x)) + α₁")
    pp.para(
        "averaged over households. The first term is the participation margin and α₁ the intensity "
        "margin; ε > 1 indicates that device spending rises more than proportionally with consumption. "
        "Average marginal effects of sector, sex of the head and education are computed as average "
        "differences in predicted *P(A > 0 | x)* and *E(A | x)*.", indent=False)
    pp.h2("Inequality of device spending")
    pp.para("The concentration of device spending across the consumption distribution is summarized by "
            "the concentration index [@kakwani1997]")
    pp.equation("C = 2 cov(yₕ, rₕ) / μ")
    pp.para("where cov is the weighted covariance, μ the weighted mean of *y* and *rₕ* the household's "
            "weighted fractional rank in *M*\u2217. *C* ranges from −1 to 1 and is positive when spending is "
            "concentrated among better-off households.", indent=False)
    pp.h2("Diagnostics and robustness")
    pp.para(
        "Discrimination of the participation model is measured by the weighted area under the ROC curve "
        "and calibration by deciles of predicted probability. Pregibon's link test checks both parts "
        "[@pregibon1980] and the modified Park test checks the Gamma variance assumption "
        "[@manning2001]. Out-of-sample accuracy is assessed with five-fold cross-validation in which whole "
        "first-stage units are held out, comparing the Gamma model with a log-normal model using smearing "
        "retransformation [@duan1983smear] and with cell-mean benchmarks. Sensitivity analyses (i) include "
        "repairs in the outcome, (ii) winsorize spending at the buyers' 99th percentile, (iii) exclude "
        "households that received a free device from a welfare scheme, (iv) replace the Gamma part with a "
        "log-normal model, (v) use unadjusted MPCE, (vi) add the extended covariates, and (vii) add a squared "
        "log-MPCE term.")
    pp.h2("Tools")
    pp.para(
        "All processing and estimation are implemented in Python 3 with NumPy, pandas and Matplotlib. "
        "The survey estimators, generalized linear models and SPSS file reader are written from their "
        "published definitions and checked against reference implementations on simulated data. Every "
        "table and figure is regenerated from the raw files by one command, so each reported number is "
        "traceable to the code and data.")

    # ------------------------------------------------------------------ V. Results
    pp.h1("Results")
    if RESULTS_READY:
        rt.write_results(pp, R, FIGS)
    else:
        pp.para(P("Section V will be written once the HCES 2022–23 files have been processed and the "
                  "validation gate has passed. Planned structure: A. Validation and sample (Tables II–III); "
                  "B. Participation and spending by sector and quintile (Figs. 1–2); C. Composition: new, "
                  "second-hand and repair (Fig. 3); D. Device categories and concentration (Figs. 4, 7); "
                  "E. States/UTs and market typology (Figs. 5–6); F. Two-part model, elasticities and "
                  "robustness (Tables IV–VI, Fig. 8)."), indent=False)
    pp.h1("Discussion")
    if RESULTS_READY:
        rt.write_discussion(pp, R)
    else:
        pp.para(P("To be written from the results: economic interpretation (Engel-curve behaviour, "
                  "participation versus intensity), implications for device makers, retailers, resale "
                  "and repair businesses by segment, links to PoME concepts (consumer demand, budget "
                  "allocation, market segmentation), and limitations."), indent=False)
        pp.h2("Limitations")
        pp.para(
            "The data describe one survey year and support associations rather than causal effects. The three "
            "item codes are combined categories without brand, model or seller information, so the estimates "
            "cannot be attributed to particular firms. Second-hand purchases cannot be distinguished from "
            "certified refurbished devices. A zero purchase does not imply that a household lacks a device. "
            "Nominal rupee differences across regions also reflect prices and product mix. Business uses of "
            "the findings require validation with recent market data.")
    pp.h1("Conclusion")
    if RESULTS_READY:
        rt.write_conclusion(pp, R)
    else:
        pp.para(P("To be written after the results."), indent=False)

    pp.h1("Acknowledgment")
    pp.para(
        "The authors thank the National Statistical Office, Ministry of Statistics and Programme "
        "Implementation, for the HCES 2022–23 unit-level data, and the Department of Industrial "
        "Engineering and Management, RV College of Engineering, for guidance. "
        + P("AI-use disclosure: the authors must state here, in their own words, how generative AI tools "
            "were used (see the AI-use declaration in the admin folder)."))
    pp.references()
    out = OUT_READY if RESULTS_READY else OUT_PENDING
    pp.save(out)
    print(f"Written {out.name}  (results ready: {RESULTS_READY})")


if __name__ == "__main__":
    build()
