"""Nominal measured-load fit, comparisons, and corrected bank trials."""
from circuit import parameters

OPTIONS={'start': (2,2.7,1198.,780.), 'refit':(2,2.7,1198.,743.),
         'meter': (2,2.57,1198.,743.), 'alternate':(1,2.7,1198.,743.),
         'lower':(1,2.7,1198.,718.), 'upper':(2,2.57,1198.,749.),
         'center':(2,2.7,1198.,744.)}

def get(label):
    order,cap,cf,cg=OPTIONS[label]
    return parameters(order,cap),cf,cg
