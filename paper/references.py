"""Reference list (IEEE style). Keys are cited in the text as [@key].

Items 'swaroop2026' ... 'zavras2023' are the peer-reviewed studies verified in Phase I.
Classic methodological references are standard citations for the methods used.
The authors must independently verify every entry before submission (course rule 2f).
"""
REFS = {
    "swaroop2026": 'B. S. Swaroop, O. Dagnelie, R. J. Nayak, A. Choudhary, and A. Singh, "Internet access and household consumption: Impact on expenditure, food diversity, and macronutrient intake in India," *Economic Analysis and Policy*, vol. 92, pp. 790–802, 2026, doi: 10.1016/j.eap.2026.06.035.',
    "kumar2024": 'S. Kumar, N. Singh, and R. K. Singh, "Evolving trends in computer availability in Indian schools and households: A state-level comparative study," *Indian Journal of Educational Technology*, vol. 6, no. 1, pp. 192–203, Jan. 2024.',
    "guha2021": 'A. Guha and M. Mukerji, "Determinants of digital divide using demand-supply framework: Evidence from India," *Australasian Journal of Information Systems*, vol. 25, 2021, doi: 10.3127/ajis.v25i0.3029.',
    "chandra2024": 'R. Chandra, J. K. Patel, S. Srivastava, A. Singh, and S. Mukherjee, "An analysis of predictors and wealth-based inequality in internet use among women in India: Aiming for better digital health outcomes," *BMC Digital Health*, vol. 2, Art. no. 38, 2024, doi: 10.1186/s44247-024-00090-z.',
    "laskar2023": 'M. H. Laskar, "Examining the emergence of digital society and the digital divide in India: A comparative evaluation between urban and rural areas," *Frontiers in Sociology*, vol. 8, Art. no. 1145221, 2023, doi: 10.3389/fsoc.2023.1145221.',
    "sinha2022": 'J. K. Sinha, "Consumer expenditure structure: Analysis based on extended linear expenditure system," *Statistical Journal of the IAOS*, vol. 38, no. 4, pp. 1473–1481, 2022, doi: 10.3233/SJI-220947.',
    "nandru2024": 'P. Nandru, M. Chendragiri, and V. Arulmurugan, "Socioeconomic determinants of ownership of payment cards, mobile money account, and government remittances of digital financial services: Evidence from India," *Journal of Financial Economic Policy*, vol. 16, no. 2, pp. 247–271, 2024, doi: 10.1108/JFEP-07-2023-0176.',
    "wallner2024": 'T. S. Wallner, J. M. B. Haslbeck, L. Magnier, and R. Mugge, "A network analysis of factors influencing the purchase intentions for refurbished electronics," *Sustainable Production and Consumption*, vol. 46, pp. 617–628, 2024, doi: 10.1016/j.spc.2024.03.009.',
    "agostini2021": 'L. Agostini, B. Bigliardi, S. Filippelli, and F. Galati, "Seller reputation, distribution and intention to purchase refurbished products," *Journal of Cleaner Production*, vol. 316, Art. no. 128296, 2021, doi: 10.1016/j.jclepro.2021.128296.',
    "barkhi2024": 'F. Barkhi, S. Ahmadi, S. Shokouhyar, R. Filieri, and M. Ramezaninia, "Key drivers and priorities of consumer decisions for refurbished electronics: A mix-method approach," *Heliyon*, vol. 10, no. 24, Art. no. e40977, 2024, doi: 10.1016/j.heliyon.2024.e40977.',
    "melo2024": 'G. Melo, L. Chomali, and A. Ishdorj, "From sweet tooth to healthy choices: How Chilean food policies are changing household diets," *Agribusiness*, vol. 40, no. 3, pp. 550–570, 2024, doi: 10.1002/agr.21917.',
    "srivastava2021": 'S. Srivastava, P. Kumar, S. Chauhan, and A. Banerjee, "Household expenditure for immunization among children in India: A two-part model approach," *BMC Health Services Research*, vol. 21, Art. no. 1001, 2021, doi: 10.1186/s12913-021-07011-0.',
    "zavras2023": 'D. Zavras and M. Chletsos, "The impact of the COVID-19 pandemic on catastrophic health expenditure in Greece," *National Accounting Review*, vol. 5, no. 4, pp. 338–355, 2023, doi: 10.3934/NAR.2023020.',
    "nso2024": 'National Statistical Office, "Survey on Household Consumption Expenditure: 2022–23," NSS Report no. 591, Ministry of Statistics and Programme Implementation, Government of India, New Delhi, 2024.',
    "microdata": 'Ministry of Statistics and Programme Implementation, "Household Consumption Expenditure Survey 2022–23: Unit-level data and data dictionary," National Data Archive, catalogue 224. [Online]. Available: https://microdata.gov.in',
    "pib2019": 'Ministry of Statistics and Programme Implementation, "Key indicators of household social consumption on education in India, NSS 75th round (July 2017–June 2018)," Press Information Bureau, Nov. 23, 2019. [Online]. Available: https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1593251',
    "duan1983": 'N. Duan, W. G. Manning, C. N. Morris, and J. P. Newhouse, "A comparison of alternative models for the demand for medical care," *Journal of Business & Economic Statistics*, vol. 1, no. 2, pp. 115–126, 1983.',
    "duan1983smear": 'N. Duan, "Smearing estimate: A nonparametric retransformation method," *Journal of the American Statistical Association*, vol. 78, no. 383, pp. 605–610, 1983.',
    "manning2001": 'W. G. Manning and J. Mullahy, "Estimating log models: To transform or not to transform?," *Journal of Health Economics*, vol. 20, no. 4, pp. 461–494, 2001.',
    "binder1983": 'D. A. Binder, "On the variances of asymptotically normal estimators from complex surveys," *International Statistical Review*, vol. 51, no. 3, pp. 279–292, 1983.',
    "lumley2004": 'T. Lumley, "Analysis of complex survey samples," *Journal of Statistical Software*, vol. 9, no. 8, pp. 1–19, 2004.',
    "kakwani1997": 'N. Kakwani, A. Wagstaff, and E. van Doorslaer, "Socioeconomic inequalities in health: Measurement, computation, and statistical inference," *Journal of Econometrics*, vol. 77, no. 1, pp. 87–103, 1997.',
    "pregibon1980": 'D. Pregibon, "Goodness of link tests for generalized linear models," *Journal of the Royal Statistical Society: Series C (Applied Statistics)*, vol. 29, no. 1, pp. 15–24, 1980.',
    "deaton1980": 'A. Deaton and J. Muellbauer, *Economics and Consumer Behavior*. Cambridge, U.K.: Cambridge University Press, 1980.',
}
