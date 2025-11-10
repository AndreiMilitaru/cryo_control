from tkinter import *
from tkinter import ttk
from tkinter import font
import re 
from functools import partial
import subprocess

root = Tk()
root.title("JPE controller")


exe_path = '.\\bin\\Cacli.exe' 
model = 'CBS10'
def validate_steps(newval):
    return re.match('^[0-9]*$', newval) is not None and len(newval) <= 4 and newval!='0'
def validate_speed(newval):
    return re.match('^([0-9]|[1-9][0-9]|[1-5][0-9][0-9]|600|)$', newval) is not None
def validate_rss(newval):
    return re.match('^([1-9]|[1-9][0-9]|[0][0-9][0-9]|100|)$', newval) is not None
def validate_scanner(newval):
    return re.match('^([0-9]|[1-9][0-9]|[1-9][0-9][0-9]|[1][0][0-1][0-9]|102[0123]|)$', newval) is not None

validate_steps_wrapper = root.register(validate_steps)
validate_rss_wrapper = root.register(validate_rss)
validate_speed_wrapper = root.register(validate_speed)
validate_scanner_wrapper = root.register(validate_scanner)

axes = 'xyz'
axes_desc = ['','', '(opt. axis)']
frames = []
buttons_plus = []
buttons_minus = []
buttons_plus_scanner = []
buttons_minus_scanner = []
buttons_stop = []
scales_scanner = []
entrys_scanner = []
entrys_step = []
entrys_rss = []
entrys_speed = []
checkbuttons_cont = []
text_status_scanner = []
speeds = []
rsss = []
steps = []
scanner_steps = []
temp = StringVar(value='293')
cb_state_vars = []
cb_scanner_vars = []

def set_continuous_motion(j):
    tmp = cb_state_vars[j].get()
    if tmp==1:
        steps[j].set('0')
        entrys_step[j].configure(state=DISABLED)
    else:
        steps[j].set('1')
        entrys_step[j].configure(state=NORMAL)
        
# def move_positioner(j, direction):
#     if cb_state_vars[j].get()==0:
#         if direction==1:
#             print('{:d}: + MOV'.format(j))
#         elif direction==0:
#             print('{:d}: - MOV'.format(j))

def get_parameters(j, direction_sign):
    if direction_sign=='+':
        direction_integer = 1
    elif direction_sign=='-':
        direction_integer = 0
    steps = entrys_step[j].get()
    rss = entrys_rss[j].get()
    speed = entrys_speed[j].get()
    temperature = temp.get()
    return direction_integer, steps, rss, speed, temperature

def on_press(event):
    j=int(str(event.widget)[6])
    direction_sign = str(event.widget)[15]
    direction_integer, steps, rss, speed, temperature = get_parameters(j, direction_sign)
    if cb_state_vars[j].get()==1:
        # print('{:s}: MOV {:s} CONT, SPEED {:s}, TEMP {:s}'.format(axes[j].capitalize(), direction_sign, speed, temperature))
        print('{:s} MOV {:d} {:d} {:s} {:s} 0 {:s} {:s} 1'.format(exe_path, j+1, direction_integer, speed, rss, temperature, model))
        subprocess.call([exe_path, 'MOV', '{:d}'.format(j+1), '{:d}'.format(direction_integer), '{:s}'.format(speed), '{:s}'.format(rss), '0', '{:s}'.format(temperature), '{:s}'.format(model), '1'])
        
def on_release(event):
    j=int(str(event.widget)[6])
    direction_sign = str(event.widget)[15]
    direction_integer, steps, rss, speed, temperature = get_parameters(j, direction_sign)
    if cb_state_vars[j].get()==1:
        # print('{:s}: STP'.format(axes[j].capitalize()))
        print('{:s} STP {:d}'.format(exe_path, j+1))
        subprocess.call([exe_path, 'STP', '{:d}'.format(j+1)])
    elif cb_state_vars[j].get()==0:
        # print('{:s}: MOV {:s}{:s}, SPEED {:s}, TEMP {:s}'.format(axes[j].capitalize(), direction_sign, steps, speed, temperature))
        print('{:s} MOV {:d} {:d} {:s} {:s} {:s} {:s} {:s} 1'.format(exe_path, j+1, direction_integer, speed, rss, steps, temperature, model))
        subprocess.call([exe_path, 'MOV', '{:d}'.format(j+1), '{:d}'.format(direction_integer), '{:s}'.format(speed), '{:s}'.format(rss), '{:s}'.format(steps), '{:s}'.format(temperature), '{:s}'.format(model), '1'])
        
def button_stop_press(event):
    j=int(str(event.widget)[6])
    cb_scanner_vars[j] = 0
    text_status_scanner[j].configure(text='OFF', font=font.nametofont("TkDefaultFont"))
    buttons_plus[j].configure(state='enable')
    buttons_minus[j].configure(state='enable')
    buttons_plus[j].bind('<Button-1>', on_press)
    buttons_plus[j].bind('<ButtonRelease-1>', on_release)
    buttons_minus[j].bind('<Button-1>', on_press)
    buttons_minus[j].bind('<ButtonRelease-1>', on_release)
    print('{:s} STP {:d}'.format(exe_path, j+1))
    subprocess.call([exe_path, 'STP', '{:d}'.format(j+1)])

def entry_scanner_return(event):
    j=int(str(event.widget)[6])
    cb_scanner_vars[j] = 0
    text_status_scanner[j].configure(text='ON', font='Helvetica 18 bold')
    buttons_plus[j].configure(state='disable')
    buttons_minus[j].configure(state='disable')
    buttons_plus[j].unbind('<Button-1>')
    buttons_plus[j].unbind('<ButtonRelease-1>')
    buttons_minus[j].unbind('<Button-1>')
    buttons_minus[j].unbind('<ButtonRelease-1>')

    print('{:s} SDC {:d} {:d}'.format(exe_path, j+1, int(entrys_scanner[j].get())))
    subprocess.call([exe_path, 'SDC', '{:d}'.format(j+1), '{:d}'.format(int(entrys_scanner[j].get()))])

def decrease_scanner_steps(j):
    old_value = scanner_steps[j].get()
    new_value = scanner_steps[j].get() - 1
    if validate_scanner(str(new_value)):
        scanner_steps[j].set(new_value)
        cb_scanner_vars[j] = 0
        text_status_scanner[j].configure(text='ON', font='Helvetica 18 bold')
        buttons_plus[j].configure(state='disable')
        buttons_minus[j].configure(state='disable')
        buttons_plus[j].unbind('<Button-1>')
        buttons_plus[j].unbind('<ButtonRelease-1>')
        buttons_minus[j].unbind('<Button-1>')
        buttons_minus[j].unbind('<ButtonRelease-1>')

        print('{:s} SDC {:d} {:d}'.format(exe_path, j + 1, int(entrys_scanner[j].get())))
        subprocess.call([exe_path, 'SDC', '{:d}'.format(j + 1), '{:d}'.format(int(entrys_scanner[j].get()))])


def increase_scanner_steps(j):
    old_value = scanner_steps[j].get()
    new_value = scanner_steps[j].get() + 1
    if validate_scanner(str(new_value)):
        scanner_steps[j].set(new_value)
        cb_scanner_vars[j] = 0
        text_status_scanner[j].configure(text='ON', font='Helvetica 18 bold')
        buttons_plus[j].configure(state='disable')
        buttons_minus[j].configure(state='disable')
        buttons_plus[j].unbind('<Button-1>')
        buttons_plus[j].unbind('<ButtonRelease-1>')
        buttons_minus[j].unbind('<Button-1>')
        buttons_minus[j].unbind('<ButtonRelease-1>')

        print('{:s} SDC {:d} {:d}'.format(exe_path, j+1, int(entrys_scanner[j].get())))
        subprocess.call([exe_path, 'SDC', '{:d}'.format(j+1), '{:d}'.format(int(entrys_scanner[j].get()))])

for j, axis in enumerate(axes):
    # root.columnconfigure(j, weight=1)
    # root.rowconfigure(j, weight=1)
    
    frames.append(ttk.Frame(root, padding="10 10 15 1", name='frame{:d}'.format(j), borderwidth=5, relief='solid'))
    frames[j].grid(column=j, row=0, sticky=(N, W, E, S))

    ax_label = ttk.Label(frames[j], text=axis.capitalize() + ' ' + axes_desc[j])
    ax_label.grid(column=0, row=0)
    
    buttons_plus.append(ttk.Button(frames[j], text="+", name='button_+_{:s}'.format(axis)))
    buttons_plus[j].grid(column=0, row=1)
    buttons_plus[j].bind('<Button-1>', on_press)
    buttons_plus[j].bind('<ButtonRelease-1>', on_release)
    buttons_minus.append(ttk.Button(frames[j], text="-", name='button_-_{:s}'.format(axis)))
    buttons_minus[j].grid(column=0, row=2)
    buttons_minus[j].bind('<Button-1>', on_press)
    buttons_minus[j].bind('<ButtonRelease-1>', on_release)
    
    
    buttons_stop.append(Button(frames[j], background='red', width=10, text="Stop",
                               name='button_stop_{:s}'.format(axis)))
    buttons_stop[j].grid(column=0, row=3)
    buttons_stop[j].bind('<ButtonRelease-1>', button_stop_press)
    
#     menubar = Menu(root)
#     root.config(menu=menubar)
#     file_menu = Menu(menubar)
#     file_menu.add_command(label='Exit', command=root.destroy)
#     menubar.add_cascade(label='File',  menu=file_menu)
    
    # menubar.add_command(label='Edit')
    lf = ttk.LabelFrame(frames[j], text='Parameters')
    lf.grid(column=0, row=4, padx=5, pady=5)
    
    steps.append(StringVar(value='1'))
    ttk.Label(lf, text='No. steps:').grid(column=0, row=0, sticky=E)
    entrys_step.append(ttk.Entry(lf, width=7, textvariable=steps[j], validate='key', validatecommand=(validate_steps_wrapper, '%P')))
    entrys_step[j].grid(column=1, row=0)
    
    rsss.append(StringVar(value='100'))
    ttk.Label(lf, text='Step size [%]:').grid(column=0, row=1, sticky=E)
    entrys_rss.append(ttk.Entry(lf, width=7, textvariable=rsss[j], validate='key', validatecommand=(validate_rss_wrapper, '%P')))
    entrys_rss[j].grid(column=1, row=1)

    speeds.append(StringVar(value='350'))
    ttk.Label(lf, text='Freq [Hz]:').grid(column=0, row=2, sticky=E)
    entrys_speed.append(ttk.Entry(lf, width=7, textvariable=speeds[j], validate='key', validatecommand=(validate_speed_wrapper, '%P')))
    entrys_speed[j].grid(column=1, row=2)

    cb_state_vars.append(IntVar(value=0))
    checkbuttons_cont.append(ttk.Checkbutton(lf, text='continuous', variable=cb_state_vars[j], command=partial(set_continuous_motion, j), onvalue=1, offvalue=0))
    checkbuttons_cont[j].grid(column=1, row=3)
#     ttk.Label(lf, text='Temperature:').grid(column=0, row=2, sticky=E)
#     ttk.Entry(lf, width=7, textvariable=temp, validate='key', validatecommand=check_num_wrapper).grid(column=1, row=2)

    # else:
    #     ttk.Separator(frames[j], orient='vertical').grid(column=0, row=0, rowspan=10,sticky=(N,S))

    scanner_mode = ttk.LabelFrame(frames[j], text='Scanner mode')
    scanner_mode.grid(column=0, row=5, padx=5, pady=5)
    scanner_steps.append(IntVar(value=1))

    # scales_scanner.append(ttk.Scale(scanner_mode, from_=int(0), to=int(1023), variable=scanner_steps[j]))
    # scales_scanner[j].grid(column=0, row=0)
    # scales_scanner[j].set(scanner_steps[j])

    entrys_scanner.append(ttk.Entry(scanner_mode, width=5, textvariable=scanner_steps[j], validate='key',
                                    validatecommand=(validate_scanner_wrapper, '%P'),
                                    ))
    entrys_scanner[j].grid(column=1, row=0)
    entrys_scanner[j].bind('<Return>', entry_scanner_return)

    buttons_plus_scanner.append(ttk.Button(scanner_mode, width=2, text='+', command=partial(increase_scanner_steps, j)))
    buttons_plus_scanner[j].grid(column=2, row=0, sticky='E')

    buttons_minus_scanner.append(ttk.Button(scanner_mode, width=2, text='-', command=partial(decrease_scanner_steps, j)))
    buttons_minus_scanner[j].grid(column=0, row=0, sticky='W')

    cb_scanner_vars.append(IntVar(value=0))
    text_status_scanner.append(
        ttk.Label(scanner_mode, text='OFF', font=font.nametofont("TkDefaultFont")))
    text_status_scanner[j].grid(column=1, row=1)



    for child in frames[j].winfo_children(): 
        child.grid_configure(padx=5, pady=5)
        
    for child in lf.winfo_children(): 
        child.grid_configure(padx=5, pady=5)

global_params_frame = ttk.Frame(root, padding="10 10 10 10", borderwidth=5, relief='solid')
global_params_frame.grid(column=0, row=1, columnspan=3, sticky=(N, W, E, S))

lf_parms = ttk.LabelFrame(global_params_frame, text='')
lf_parms.grid(column=1, row=0)

ttk.Label(lf_parms, text='Temperature [K]:').grid(column=0, row=0, padx=5, pady=5)
ttk.Entry(lf_parms, width=7, textvariable=temp, validate='key', validatecommand=validate_speed_wrapper).grid(column=1, row=0, padx=5, pady=5)


root.mainloop()