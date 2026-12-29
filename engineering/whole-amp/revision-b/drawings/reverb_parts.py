"""Assign package candidates. Include the exact command capacitor and leave all ordering on hold."""

JST='https://www.jst-mfg.com/product/pdf/eng/ePH.pdf'
BOURNS='https://www.bourns.com/docs/product-datasheets/3296.pdf'
YAGEO='https://www.yageogroup.com/component-documentation/download/specsheet/'


def provision(parts):
    def set_part(ref,package,stock,source):
        p=parts[ref]
        assert p['footprint']=='',ref
        p.update(footprint=package,fields={'MPN':stock,'Review':'Prototype candidate. Do not buy.'},datasheet=source)
    for n in range(630,649):
        ref='R'+str(n)
        code={'100k':'100K','1k':'1K','150k':'150K','200k':'200K','4.32k':'4K32',
              '10k':'10K','1M':'1M','47k':'47K','1.8k':'1K8'}[parts[ref]['value']]
        mpn='RC0805FR-07'+code+'L'
        set_part(ref,'Resistor_SMD:R_0805_2012Metric',mpn,YAGEO+mpn)
    for ref,mpn in [('C630','CC0805FRNPO9BN100'),('C631','CC0805FRNPO9BN102'),
                    *((f'C{n}','CC0805KRX7R9BB104') for n in range(633,639))]:
        set_part(ref,'Capacitor_SMD:C_0805_2012Metric',mpn,YAGEO+mpn)
    set_part('C632','Capacitor_THT:C_Rect_L7.2mm_W5.0mm_P5.00mm','R82DC4100AA60J',
             'https://search.kemet.com/component-documentation/download/specsheet/R82DC4100AA60J')
    for ref,mpn in [('RV630','3296W-1-104LF'),('RV631','3296W-1-503LF')]:
        set_part(ref,'Renegade_Selected:Bourns_3296W_TopAdjust_P2.54',mpn,BOURNS)
    set_part('R616','Renegade_Selected:Yageo_FMP200_P15.24_Drill0.9','FMP200JR-52-560R',YAGEO+'FMP200JR-52-560R')
    set_part('JR7','Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical','B4B-PH-K-S(LF)(SN)',JST)
    parts['NT630']['footprint']='NetTie:NetTie-3_SMD_Pad2.0mm'
    parts['NT630']['fields']={'Review':'Copper junction. No purchased part. Check the return impedance when layout resumes.'}
    parts['D341']['fields']={'MPN':'1N4007RLG'}
    for ref in ('D603','D604'):
        parts[ref]['fields']={'Review':'BZX55C27-TAP bench reference. Hold until hot leakage and pulse checks pass.'}
    parts['U631']['fields']={'MPN':'OPA134PA'}
    for r,mpn,link,note in [
       ('R601','MBB02070C1374FC100','https://www.vishay.com/docs/28766/mbxsma.pdf','Check hot resistance, voltage and lead form.'),
       ('C603','224CL0045','https://datasheet.lcsc.com/datasheet/pdf/fe8ce22493d5a958fc45c0f9c3442d0d.pdf?productCode=C47917108','Form and support the leads. Check the actual sample.'),
       ('JR2','B2B-EH-A(LF)(SN)','https://www.jst-mfg.com/product/pdf/eng/eEH.pdf','Use EHR-2. Check the lock.'),
       ('JR3','B2B-PH-K-S(LF)(SN)',JST,'PHR-2 trial only. Check the housing beside C604.'),
       ('JR6','22232051','https://www.molex.com/en-us/products/part-detail/22232051','Use the 2695-5R friction ramp. Check the lock and wire exit.')]:
        parts[r].update(fields={'MPN':mpn,'Review':note},datasheet=link)
